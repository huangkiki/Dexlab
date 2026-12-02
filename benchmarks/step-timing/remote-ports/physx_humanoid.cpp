#include <PxPhysicsAPI.h>
#include <algorithm>
#include <chrono>
#include <cmath>
#include <extensions/PxDefaultSimulationFilterShader.h>
#include <fstream>
#include <iostream>
#include <map>
#include <memory>
#include <nlohmann/json.hpp>
#include <set>
#include <string>
#include <vector>

using namespace physx;
using Json = nlohmann::json;
using Clock = std::chrono::steady_clock;
using Event = std::pair<unsigned, unsigned>;

static std::set<Event> blocked;
static PxVec3 vec(const Json &v) { return PxVec3(v.at(0), v.at(1), v.at(2)); }
static PxQuat quat(const Json &v) {
  return PxQuat(v.at(1), v.at(2), v.at(3), v.at(0)).getNormalized();
}
static PxTransform transform(const Json &p, const Json &q) {
  return PxTransform(vec(p), quat(q));
}
static PxFilterFlags filter(PxFilterObjectAttributes, PxFilterData a,
                            PxFilterObjectAttributes, PxFilterData b,
                            PxPairFlags &flags, const void *, PxU32) {
  if (!(a.word0 & b.word1) && !(b.word0 & a.word1))
    return PxFilterFlag::eSUPPRESS;
  if (a.word2 == b.word2 || (a.word2 && a.word2 == b.word3) ||
      (b.word2 && b.word2 == a.word3) ||
      blocked.count(std::minmax(a.word2, b.word2)))
    return PxFilterFlag::eSUPPRESS;
  flags = PxPairFlag::eCONTACT_DEFAULT;
  return PxFilterFlag::eDEFAULT;
}

// PhysX does not have an analytic cylinder or ellipsoid collider. The source
// smooth surfaces are sampled only for the explicitly approximate 100-object
// port.
static PxShape *convexShape(PxPhysics &physics, const std::string &kind,
                            PxVec3 size, PxMaterial &material) {
  std::vector<PxVec3> pts;
  const int sectors = 16;
  if (kind == "mjGEOM_CYLINDER") {
    for (int k = 0; k < sectors; ++k) {
      const float t = PxTwoPi * k / sectors;
      for (float z : {-size.y, size.y})
        pts.emplace_back(size.x * std::cos(t), size.x * std::sin(t), z);
    }
  } else {
    pts.emplace_back(0, 0, -size.z);
    pts.emplace_back(0, 0, size.z);
    for (int j = 1; j < 8; ++j) {
      const float phi = PxPi * j / 8;
      for (int k = 0; k < sectors; ++k) {
        const float t = PxTwoPi * k / sectors;
        pts.emplace_back(size.x * std::sin(phi) * std::cos(t),
                         size.y * std::sin(phi) * std::sin(t),
                         size.z * std::cos(phi));
      }
    }
  }
  PxConvexMeshDesc hull;
  hull.points.count = PxU32(pts.size());
  hull.points.stride = sizeof(PxVec3);
  hull.points.data = pts.data();
  hull.flags = PxConvexFlag::eCOMPUTE_CONVEX;
  auto *mesh = PxCreateConvexMesh(PxCookingParams(physics.getTolerancesScale()),
                                  hull, physics.getPhysicsInsertionCallback());
  if (!mesh)
    throw std::runtime_error("Native convex cooking failed for " + kind);
  auto *result =
      physics.createShape(PxConvexMeshGeometry(mesh), material, true);
  mesh->release();
  return result;
}

struct Hinge {
  PxD6Joint *joint;
  PxRigidDynamic *parent;
  PxRigidDynamic *child;
  PxVec3 localAxis;
  double q0, springRef, stiffness, damping;
  int motor;
};

class Scene {
  PxDefaultAllocator allocator;
  PxDefaultErrorCallback errors;
  PxFoundation *foundation;
  PxPhysics *physics;
  PxDefaultCpuDispatcher *dispatcher;
  PxScene *scene;
  std::vector<PxRigidDynamic *> bodies;
  std::vector<Hinge> hinges;
  std::vector<double> gear;
  size_t torso = 0;
  bool implicit;
  std::vector<PxRigidDynamic *> intermediates;

public:
  Scene(const Json &model, bool implicitDrives) : implicit(implicitDrives) {
    foundation = PxCreateFoundation(PX_PHYSICS_VERSION, allocator, errors);
    physics =
        PxCreatePhysics(PX_PHYSICS_VERSION, *foundation, PxTolerancesScale());
    PxInitExtensions(*physics, nullptr);
    dispatcher = PxDefaultCpuDispatcherCreate(0);
    PxSceneDesc desc(physics->getTolerancesScale());
    desc.cpuDispatcher = dispatcher;
    desc.gravity = vec(model.at("gravity"));
    desc.filterShader = filter;
    scene = physics->createScene(desc);
    if (!scene)
      throw std::runtime_error("Could not create PhysX scene");
    const auto &defs = model.at("bodies");
    gear = model.at("gears").get<std::vector<double>>();
    std::map<std::string, int> motors;
    for (size_t i = 0; i < gear.size(); ++i)
      motors.emplace(model.at("motors").at(i).get<std::string>(), i);
    for (int code : model.at("excludes"))
      blocked.insert(std::minmax(unsigned(code >> 16), unsigned(code & 65535)));
    bodies.resize(defs.size());
    for (size_t id = 1; id < defs.size(); ++id) {
      const auto &b = defs.at(id);
      auto *body = physics->createRigidDynamic(transform(b["pos"], b["quat"]));
      if (!body)
        throw std::runtime_error("Could not create dynamic body");
      body->setCMassLocalPose(transform(b["inertial_pos"], b["inertial_quat"]));
      body->setMass(b["mass"]);
      body->setMassSpaceInertiaTensor(vec(b["inertia"]));
      body->setLinearDamping(0);
      body->setAngularDamping(0);
      body->setMaxAngularVelocity(1000);
      body->setSleepThreshold(0);
      body->setSolverIterationCounts(16, 4);
      bodies[id] = body;
      if (b["name"].get<std::string>().find("torso") != std::string::npos)
        torso = id;
    }
    for (const auto &g : model.at("geoms")) {
      auto pos = transform(g["pos"], g["quat"]);
      auto size = vec(g["size"]);
      float mu = g["friction"][0];
      auto *mat = physics->createMaterial(mu, mu, 0);
      PxShape *shape = nullptr;
      const auto kind = g["kind"].get<std::string>();
      if (kind == "mjGEOM_PLANE" || kind == "mjGEOM_CAPSULE")
        pos.q = pos.q * PxShortestRotation(PxVec3(1, 0, 0), PxVec3(0, 0, 1));
      if (kind == "mjGEOM_PLANE")
        shape = physics->createShape(PxPlaneGeometry(), *mat, true);
      else if (kind == "mjGEOM_SPHERE")
        shape = physics->createShape(PxSphereGeometry(size.x), *mat, true);
      else if (kind == "mjGEOM_CAPSULE")
        shape =
            physics->createShape(PxCapsuleGeometry(size.x, size.y), *mat, true);
      else if (kind == "mjGEOM_BOX")
        shape = physics->createShape(PxBoxGeometry(size), *mat, true);
      else if (kind == "mjGEOM_ELLIPSOID" || kind == "mjGEOM_CYLINDER")
        shape = convexShape(*physics, kind, size, *mat);
      else
        throw std::runtime_error("Unsupported exact collider " + kind);
      shape->setSimulationFilterData(PxFilterData(g["contype"], g["affinity"],
                                                  g["weld"], g["parent_weld"]));
      shape->setLocalPose(pos);
      shape->setContactOffset(0.002f);
      const int id = g["body"];
      if (id)
        bodies[id]->attachShape(*shape);
      else {
        auto *base = physics->createRigidStatic(PxTransform(PxIdentity));
        base->attachShape(*shape);
        scene->addActor(*base);
      }
      shape->release();
      mat->release();
    }
    for (size_t id = 1; id < bodies.size(); ++id)
      scene->addActor(*bodies[id]);
    for (size_t id = 1; id < bodies.size(); ++id) {
      const auto &b = defs[id];
      PxRigidDynamic *child = bodies[id];
      PxRigidDynamic *parent = bodies[b["parent"].get<int>()];
      if (!parent)
        continue;
      const auto &joints = b["joints"];
      if (joints.empty()) {
        auto rel = parent->getGlobalPose().transformInv(child->getGlobalPose());
        PxFixedJointCreate(*physics, parent, rel, child,
                           PxTransform(PxIdentity));
        continue;
      }
      for (size_t k = 0; k < joints.size(); ++k) {
        const auto &j = joints[k];
        if (j["kind"] != "mjJNT_HINGE")
          throw std::runtime_error("Unsupported nonhinge articulation");
        auto axis = vec(j["axis"]).getNormalized();
        const PxTransform anchor(vec(j["anchor"]),
                                 PxShortestRotation(PxVec3(1, 0, 0), axis));
        auto *next = child;
        if (k + 1 < joints.size()) {
          next = physics->createRigidDynamic(anchor);
          next->setMass(0.001f);
          next->setMassSpaceInertiaTensor(PxVec3(0.0001f));
          next->setActorFlag(PxActorFlag::eDISABLE_GRAVITY, true);
          next->setLinearDamping(0);
          next->setAngularDamping(0);
          intermediates.push_back(next);
          next->setMaxAngularVelocity(1000);
          next->setSleepThreshold(0);
          next->setSolverIterationCounts(16, 4);
          scene->addActor(*next);
        }
        auto local = parent->getGlobalPose().transformInv(anchor);
        auto *hinge =
            PxD6JointCreate(*physics, parent, local, next,
                            next->getGlobalPose().transformInv(anchor));
        if (!hinge)
          throw std::runtime_error("Could not allocate hinge");
        hinge->setMotion(PxD6Axis::eTWIST, PxD6Motion::eFREE);
        if (implicit) {
          hinge->setDrive(
              PxD6Drive::eTWIST,
              PxD6JointDrive(j["stiffness"], j["damping"], PX_MAX_F32, false));
          const float target =
              j["spring_ref"].get<float>() - j["initial"].get<float>();
          hinge->setDrivePosition(
              PxTransform(PxVec3(0), PxQuat(target, PxVec3(1, 0, 0))));
        }
        if (!j["limits"].empty()) {
          float q0 = j["initial"];
          float lo = j["limits"][0], hi = j["limits"][1];
          hinge->setTwistLimit(PxJointAngularLimitPair(lo - q0, hi - q0));
          hinge->setMotion(PxD6Axis::eTWIST, PxD6Motion::eLIMITED);
        }
        const auto it = motors.find(j["name"].get<std::string>());
        hinges.push_back({hinge, parent, next, local.q.rotate(PxVec3(1, 0, 0)),
                          j["initial"], j["spring_ref"], j["stiffness"],
                          j["damping"], it == motors.end() ? -1 : it->second});
        parent = next;
      }
    }
  }
  void control(const double *cmd) {
    for (auto &h : hinges) {
      const double angle = h.q0 + h.joint->getTwistAngle();
      const double active = h.motor < 0 ? 0 : cmd[h.motor] * gear[h.motor];
      const double tau =
          implicit ? active
                   : active - h.stiffness * (angle - h.springRef) -
                         h.damping * h.joint->getRelativeAngularVelocity().x;
      const PxVec3 torque =
          float(tau) * h.parent->getGlobalPose().q.rotate(h.localAxis);
      h.parent->addTorque(-torque);
      h.child->addTorque(torque);
    }
  }
  void step(float dt) {
    scene->simulate(dt);
    scene->fetchResults(true);
  }
  PxVec3 torsoPos() const { return bodies.at(torso)->getGlobalPose().p; }
  double initialError(const Json &defs) const {
    double max = 0;
    for (size_t i = 1; i < bodies.size(); ++i)
      max = std::max(max,
                     double((bodies[i]->getGlobalPose().p - vec(defs[i]["pos"]))
                                .magnitude()));
    return max;
  }
  double maxDummyAngularSpeed() const {
    double maximum = 0;
    for (const auto *b : intermediates)
      maximum = std::max(maximum, double(b->getAngularVelocity().magnitude()));
    return maximum;
  }
  double maxBodyAngularSpeed() const {
    double maximum = 0;
    for (size_t i = 1; i < bodies.size(); ++i)
      maximum = std::max(maximum,
                         double(bodies[i]->getAngularVelocity().magnitude()));
    return maximum;
  }
  ~Scene() {
    scene->release();
    dispatcher->release();
    PxCloseExtensions();
    physics->release();
    foundation->release();
  }
};

int main(int argc, char **argv) {
  if (argc != 6) {
    std::cerr << "expected model, controls, reference, output, passive mode\n";
    return 2;
  }
  try {
    const bool implicit = std::string(argv[5]) == "implicit";
    auto model = Json::parse(std::ifstream(argv[1]));
    auto ref = Json::parse(std::ifstream(argv[3]));
    const size_t nu = model["gears"].size();
    std::ifstream in(argv[2], std::ios::binary | std::ios::ate);
    const auto size = size_t(in.tellg());
    if (!nu || size % (nu * sizeof(double)))
      throw std::runtime_error("Invalid controls");
    std::vector<double> controls(size / sizeof(double));
    in.seekg(0);
    in.read(reinterpret_cast<char *>(controls.data()), size);
    const int steps = int(controls.size() / nu);
    std::map<int, Json> reference;
    for (const auto &row : ref["frames"])
      reference[row["step"].get<int>()] = row;
    Json out = {{"status", "approximate"},
                {"steps", steps},
                {"samples_us", Json::array()},
                {"trace", Json::array()},
                {"dt", model["dt"]},
                {"source_sha256", ref["scene_sha256"]},
                {"control_sha256", ref["control_sha256"]}};
    for (int pass = 0; pass < 4; ++pass) {
      Scene scene(model, implicit);
      out["max_origin_error_m"] = scene.initialError(model["bodies"]);
      double elapsed = 0;
      for (int step = 1; step <= steps; ++step) {
        scene.control(controls.data() + (step - 1) * nu);
        auto start = Clock::now();
        scene.step(model["dt"]);
        elapsed +=
            std::chrono::duration<double, std::micro>(Clock::now() - start)
                .count();
        if (pass == 0) {
          auto dummy = scene.maxDummyAngularSpeed(),
               real = scene.maxBodyAngularSpeed();
          if (!out.contains("first_aux_speed_100_rad_s") && dummy > 100)
            out["first_aux_speed_100_rad_s"] = {
                {"step", step},
                {"dummy_omega_rad_s", dummy},
                {"physical_body_omega_rad_s", real}};
          if (!out.contains("first_physical_speed_100_rad_s") && real > 100)
            out["first_physical_speed_100_rad_s"] = {
                {"step", step},
                {"dummy_omega_rad_s", dummy},
                {"physical_body_omega_rad_s", real}};
        }
        if (pass == 0 && reference.count(step)) {
          auto xyz = scene.torsoPos();
          if (!xyz.isFinite())
            throw std::runtime_error("Nonfinite torso");
          auto expected = vec(reference[step]["torso_xyz_m"]);
          out["trace"].push_back(
              {{"step", step},
               {"torso_xyz_m", {xyz.x, xyz.y, xyz.z}},
               {"reference_torso_xyz_m", reference[step]["torso_xyz_m"]},
               {"gap_m", (xyz - expected).magnitude()}});
        }
      }
      if (pass)
        out["samples_us"].push_back(elapsed / steps);
    }
    out["passive_drive"] = implicit ? "implicit D6 spring and damper"
                                    : "external explicit spring and damper";
    std::ofstream(argv[4]) << out.dump(2) << "\n";
  } catch (const std::exception &e) {
    std::cerr << e.what() << "\n";
    return 1;
  }
}
