#include <raisim/World.hpp>
#include <set>
#include "rigid_runner.hpp"

class Scene {
  raisim::World world;
  std::vector<raisim::SingleBodyObject*> dynamic;
public:
  explicit Scene(const Json& spec) {
    const auto g=spec.at("gravity").get<Vec>();
    world.setGravity({g[0],g[1],g[2]});
    world.setTimeStep(spec.at("timestep_s"));
    world.setSleepingEnabled(false);
    world.setMaterialPairProp("body","body",1,0,0,1,0.001);
    for (const auto& b: spec.at("bodies")) {
      const auto size=b.at("half_sizes").get<Vec>(), pos=b.at("position").get<Vec>();
      const auto q=b.at("quaternion_xyzw").get<Quat>();
      const double mass=b.at("mass");
      raisim::SingleBodyObject* body;
      if (b["type"]=="plane") {
        if (std::abs(q[3]-1)<1e-9) {
          world.addGround(pos[2],"body");
          continue;
        }
        // RaiSim exposes horizontal half spaces. The tilted contact surface
        // is represented by a wide, static slab with its upper face on the plane.
        const Eigen::Quaterniond quat(q[3],q[0],q[1],q[2]);
        const Eigen::Vector3d center(pos[0],pos[1],pos[2]);
        auto* slab=world.addBox(400,400,1,1,"body");
        slab->setBodyType(raisim::BodyType::STATIC);
        slab->setOrientation(quat.toRotationMatrix());
        slab->setPosition(Eigen::Vector3d(center-0.5*(quat*Eigen::Vector3d::UnitZ())));
        continue;
      }
      if (b["type"]=="box") body=world.addBox(2*size[0],2*size[1],2*size[2],mass>0?mass:1,"body");
      else if (b["type"]=="sphere") body=world.addSphere(size[0],mass,"body");
      else throw std::runtime_error("unsupported shape");
      if (!mass) body->setBodyType(raisim::BodyType::STATIC);
      body->setOrientation(q[3],q[0],q[1],q[2]); body->setPosition(pos[0],pos[1],pos[2]);
      if (mass>0) {
        const auto v=b.at("linear_velocity").get<Vec>(), w=b.at("angular_velocity").get<Vec>();
        body->setLinearDamping(0); body->setAngularDamping({0,0,0});
        body->setVelocity(v[0],v[1],v[2],w[0],w[1],w[2]); dynamic.push_back(body);
      }
    }
  }
  void step(double) { world.integrate(); }
  Json observe(const Json& spec) {
    const int steps = spec.at("steps");
    const auto& bodies = spec.at("bodies");
    const bool pile = spec.at("scene") == "boxpile";
    if (world.getObjectCount() != bodies.size()) throw std::runtime_error("unmapped native object");
    const auto target = [&](size_t a, size_t b) {
      if (pile) return bodies[a]["type"] == "box" && bodies[a]["mass"] == 0 && bodies[b]["mass"] != 0;
      return bodies[a]["type"] == "sphere" && bodies[b]["type"] == "box" && bodies[b]["mass"] != 0;
    };
    int first = 0;
    size_t sum = 0;
    Json checkpoints = Json::array();
    for (int n = 1; n <= steps; ++n) {
      world.integrate();
      std::set<size_t> points;
      for (size_t id = 0; id < bodies.size(); ++id) {
        for (const auto& contact : world.getObject(id)->getContacts()) {
          if (contact.getDepth() > 0) continue;
          points.insert(contact.getIndexContactProblem());
          const auto pair = contact.getPairObjectIndex();
          if (!first && (target(id, pair) || target(pair, id))) first = n;
        }
      }
      sum += points.size();
      if (n == 1 || n % (steps / 10) == 0)
        checkpoints.push_back({{"step", n}, {"contact_count", points.size()}});
    }
    return {{"mean_contact_count", double(sum) / steps}, {"observations", steps},
            {"contact_definition", "Unique RaiSim contact-problem indices with signed separation <= 0"},
            {"checkpoints", checkpoints}, {"failure", nullptr}, {"first_event_step", first},
            {"event", pile ? "box / side wall" : "ball / stone"}};
  }
  std::vector<Vec> positions() const {
    std::vector<Vec> out; for(const auto* body:dynamic) {
      auto p=body->getPosition(); out.push_back({p[0],p[1],p[2]});
    } return out;
  }
};
int main(int argc,char** argv) {
  try {
    if (argc == 4 && std::string(argv[1]) == "--contacts") {
      std::ifstream input(argv[2]);
      const Json spec = Json::parse(input);
      Scene scene(spec);
      std::ofstream(argv[3]) << scene.observe(spec).dump(2) << '\n';
      return 0;
    }
    return run<Scene>(argc, argv);
  }
  catch(const std::exception& e) { std::cerr << e.what() << '\n';return 1; }
}
