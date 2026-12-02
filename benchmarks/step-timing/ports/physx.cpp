#include <PxPhysicsAPI.h>
#include <cstring>
#include "rigid_runner.hpp"

using namespace physx;

static PxVec3 vector(const Json& item) {
  const auto a = item.get<Vec>();
  return PxVec3(a[0],a[1],a[2]);
}

// Optional contact reports are enabled only for the independent validation replay.
class ContactObserver final : public PxSimulationEventCallback {
public:
  int step = 0;
  int firstEvent = 0;
  int nonpositivePoints = 0;
  unsigned long long totalPoints = 0;
  const char* target;
  explicit ContactObserver(const char* name) : target(name) {}
  void onConstraintBreak(PxConstraintInfo*, PxU32) override {}
  void onWake(PxActor**, PxU32) override {}
  void onSleep(PxActor**, PxU32) override {}
  void onTrigger(PxTriggerPair*, PxU32) override {}
  void onAdvance(const PxRigidBody* const*, const PxTransform*, PxU32) override {}
  void onContact(const PxContactPairHeader& header, const PxContactPair* pairs, PxU32 count) override {
    const char* a = header.actors[0]->getName();
    const char* b = header.actors[1]->getName();
    const bool selected = (std::strcmp(a, target) == 0 && std::strcmp(b, "box") == 0)
                       || (std::strcmp(b, target) == 0 && std::strcmp(a, "box") == 0);
    for (PxU32 i = 0; i < count; ++i) {
      const auto& pair = pairs[i];
      std::vector<PxContactPairPoint> points(pair.contactCount);
      if (points.empty()) continue;
      const auto extracted = pair.extractContacts(points.data(), pair.contactCount);
      for (PxU32 j = 0; j < extracted; ++j) {
        if (points[j].separation <= 0) {
          ++nonpositivePoints;
          ++totalPoints;
          if (selected && firstEvent == 0) firstEvent = step;
        }
      }
    }
  }
};

static PxFilterFlags observeFilter(PxFilterObjectAttributes a, PxFilterData x,
                                  PxFilterObjectAttributes b, PxFilterData y,
                                  PxPairFlags& flags, const void* block, PxU32 bytes) {
  const auto result = PxDefaultSimulationFilterShader(a, x, b, y, flags, block, bytes);
  flags |= PxPairFlag::eNOTIFY_TOUCH_FOUND | PxPairFlag::eNOTIFY_TOUCH_PERSISTS
         | PxPairFlag::eNOTIFY_CONTACT_POINTS;
  return result;
}

class Scene {
  PxDefaultAllocator allocator;
  PxDefaultErrorCallback errors;
  PxFoundation* foundation;
  PxPhysics* physics;
  PxDefaultCpuDispatcher* dispatcher;
  PxScene* scene;
  std::vector<PxRigidDynamic*> dynamic;
public:
  explicit Scene(const Json& spec, ContactObserver* observer = nullptr) {
    foundation = PxCreateFoundation(PX_PHYSICS_VERSION, allocator, errors);
    if (!foundation) throw std::runtime_error("PxCreateFoundation failed");
    physics = PxCreatePhysics(PX_PHYSICS_VERSION, *foundation, PxTolerancesScale());
    if (!physics) throw std::runtime_error("PxCreatePhysics failed");
    dispatcher = PxDefaultCpuDispatcherCreate(0);
    PxSceneDesc desc(physics->getTolerancesScale());
    desc.gravity = vector(spec.at("gravity"));
    desc.cpuDispatcher = dispatcher;
    desc.filterShader = observer ? observeFilter : PxDefaultSimulationFilterShader;
    desc.simulationEventCallback = observer;
    scene = physics->createScene(desc);
    if (!scene) throw std::runtime_error("createScene failed");
    for (const auto& b : spec.at("bodies")) {
      const auto size = vector(b.at("half_sizes"));
      const auto position = vector(b.at("position"));
      const auto q = b.at("quaternion_xyzw").get<Quat>();
      const PxQuat rotation(q[0],q[1],q[2],q[3]);
      const PxTransform pose(position, rotation);
      const float mu = b.at("friction").at(0);
      PxMaterial* material = physics->createMaterial(mu, mu, 0);
      PxRigidActor* actor;
      if (b["type"] == "plane") {
        const auto normal = rotation.rotate(PxVec3(0,0,1));
        actor = PxCreatePlane(*physics, PxPlane(normal,-normal.dot(position)),*material);
      } else {
        if (b["mass"] == 0) {
          actor = physics->createRigidStatic(pose);
        } else {
          auto* body = physics->createRigidDynamic(pose);
          body->setMass(b.at("mass"));
          body->setMassSpaceInertiaTensor(vector(b.at("inertia")));
          body->setLinearVelocity(vector(b.at("linear_velocity")));
          body->setAngularVelocity(vector(b.at("angular_velocity")));
          body->setAngularDamping(0); body->setLinearDamping(0); body->setSleepThreshold(0);
          actor = body;
          dynamic.push_back(body);
        }
        if (b["type"] == "box") {
          PxRigidActorExt::createExclusiveShape(*actor, PxBoxGeometry(size), *material);
        } else if (b["type"] == "sphere") {
          PxRigidActorExt::createExclusiveShape(*actor, PxSphereGeometry(size.x), *material);
        } else throw std::runtime_error("unsupported shape");
      }
      if (observer) {
        actor->setName(b["type"] == "plane" ? "plane" :
                       b["type"] == "sphere" ? "ball" :
                       b["mass"] == 0 ? "wall" : "box");
      }
      scene->addActor(*actor);
      material->release();
    }
  }
  void step(double dt) { scene->simulate(dt); scene->fetchResults(true); }
  std::vector<Vec> positions() const {
    std::vector<Vec> out;
    for (const auto* body : dynamic) {
      const auto p=body->getGlobalPose().p; out.push_back({p.x,p.y,p.z});
    }
    return out;
  }
  ~Scene() { scene->release(); dispatcher->release(); physics->release(); foundation->release(); }
};
int main(int argc,char** argv) {
  try {
    if (argc == 4 && std::string(argv[1]) == "--observe") {
      std::ifstream input(argv[2]);
      const auto spec = Json::parse(input);
      bool boxpile = spec.at("scene") == "boxpile";
      ContactObserver observer(boxpile ? "wall" : "ball");
      Scene scene(spec, &observer);
      const int steps = spec.at("steps");
      Json trace = Json::array();
      for (int step = 1; step <= steps; ++step) {
        observer.step = step;
        observer.nonpositivePoints = 0;
        scene.step(spec.at("timestep_s"));
        if (step == 1 || step % std::max(1, steps / 10) == 0 || step == steps) {
          auto positions = scene.positions();
          int beyondWall = 0;
          if (boxpile) for (const auto& xyz : positions) beyondWall += xyz[0] < -2.02 || xyz[1] < -2.02;
          trace.push_back({{"step",step}, {"first_dynamic_xyz_m",positions.at(0)},
                           {"box_centers_past_wall_outer_face", boxpile ? Json(beyondWall) : Json(nullptr)},
                           {"nonpositive_contact_points",observer.nonpositivePoints}});
        }
      }
      std::ofstream out(argv[3]);
      out << Json{{"event",boxpile ? "box/side-wall contact" : "ball/stone contact"},
                  {"first_event_step",observer.firstEvent},
                  {"mean_nonpositive_contact_points",double(observer.totalPoints) / steps}, {"trace",trace}}.dump(2);
      return out && observer.firstEvent > 0 ? 0 : 2;
    }
    return run<Scene>(argc, argv);
  }
  catch(const std::exception& e) { std::cerr << e.what() << '\n'; return 1; }
}
