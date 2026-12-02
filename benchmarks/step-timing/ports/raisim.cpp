#include <raisim/World.hpp>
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
  std::vector<Vec> positions() const {
    std::vector<Vec> out; for(const auto* body:dynamic) {
      auto p=body->getPosition(); out.push_back({p[0],p[1],p[2]});
    } return out;
  }
};
int main(int argc,char** argv) {
  try { return run<Scene>(argc, argv); }
  catch(const std::exception& e) { std::cerr << e.what() << '\n';return 1; }
}
