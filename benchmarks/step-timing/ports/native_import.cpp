// Probe the native scene reader before attempting a semantic model port.
#include <iostream>
#include <exception>
#ifdef USE_RAISIM
#include <raisim/World.hpp>
#else
#include <PxPhysicsAPI.h>
using namespace physx;
#endif

int main(int argc, char** argv) {
  if (argc!=2) return 2;
  try {
#ifdef USE_RAISIM
    raisim::World world{std::string(argv[1])};
    size_t dof=0, actuators=0, sensors=0;
    for (auto* obj:world.getObjList()) {
      if (obj->getObjectType()==raisim::ObjectType::ARTICULATED_SYSTEM) {
        auto* as=static_cast<raisim::ArticulatedSystem*>(obj);
        dof+=as->getDOF();
        actuators+=as->getActuators().size();
        for (const auto* set:as->getSensorSets()) sensors+=set->getSensors().size();
      } else if (obj->getBodyType()==raisim::BodyType::DYNAMIC) {
        dof+=6;
      }
    }
    std::cout << "native_objects=" << world.getObjList().size() << ",nv=" << dof
              << ",actuators=" << actuators << ",sensors=" << sensors << '\n';
#else
    PxDefaultAllocator alloc;
    PxDefaultErrorCallback errors;
    auto* foundation=PxCreateFoundation(PX_PHYSICS_VERSION,alloc,errors);
    auto* physics=PxCreatePhysics(PX_PHYSICS_VERSION,*foundation,PxTolerancesScale());
    PxInitExtensions(*physics,nullptr);
    auto* registry=PxSerialization::createSerializationRegistry(*physics);
    PxDefaultFileInputData input(argv[1]);
    auto* collection=PxSerialization::createCollectionFromXml(input,PxCookingParams(physics->getTolerancesScale()),*registry);
    if (!collection) { std::cout << "native_objects=0; PhysX RepX reader rejected document\n"; return 1; }
    std::cout << "native_objects=" << collection->getNbObjects() << '\n';
    collection->release(); registry->release(); PxCloseExtensions(); physics->release(); foundation->release();
#endif
    return 0;
  } catch (const std::exception& e) {std::cerr << e.what()<<'\n'; return 1;}
}
