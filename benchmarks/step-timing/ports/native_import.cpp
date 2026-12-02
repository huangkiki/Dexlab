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
    std::cout << "native_objects=" << world.getObjList().size() << '\n';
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
