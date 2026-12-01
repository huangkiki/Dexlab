// Read the frozen mesh once, then solve exactly one step per binary force array.
#include <BulletSoftBody/btSoftBodyRigidBodyCollisionConfiguration.h>
#include <BulletSoftBody/btSoftRigidDynamicsWorld.h>
#include <btBulletDynamicsCommon.h>

#include "native_worker_io.hpp"

static btVector3 vector3(const double* values) {
    return {btScalar(values[0]), btScalar(values[1]), btScalar(values[2])};
}

int main() {
    GarmentInput input;
    if (!input.read())
        return 2;
    const auto& settings = input.settings;
    const auto& faces = input.faces;
    const auto n = input.masses.size();

    btSoftBodyRigidBodyCollisionConfiguration config;
    btCollisionDispatcher dispatcher(&config);
    btDbvtBroadphase broadphase;
    btSequentialImpulseConstraintSolver solver;
    btSoftRigidDynamicsWorld world(&dispatcher, &broadphase, &solver, &config);
    world.setGravity(vector3(settings + 1));
    auto& info = world.getWorldInfo();
    info.m_gravity = world.getGravity();
    info.m_sparsesdf.Initialize();

    btBoxShape table(vector3(settings + 7));
    table.setMargin(settings[10]);
    btRigidBody body(0, nullptr, &table);
    btTransform pose;
    pose.setIdentity();
    pose.setOrigin(vector3(settings + 4));
    body.setWorldTransform(pose);
    body.setFriction(.5);
    world.addRigidBody(&body);

    std::vector<btVector3> points;
    std::vector<btScalar> weights;
    for (uint32_t i = 0; i < n; ++i) {
        points.push_back(vector3(input.xyz.data() + 3 * i));
        weights.push_back(input.masses[i]);
    }
    btSoftBody cloth(&info, n, points.data(), weights.data());
    auto* stretch = cloth.appendMaterial();
    stretch->m_kLST = .8;
    stretch->m_kAST = .8;
    for (size_t i = 0; i < faces.size(); i += 3) {
        const int a = faces[i], b = faces[i + 1], c = faces[i + 2];
        cloth.appendLink(a, b, stretch, true);
        cloth.appendLink(b, c, stretch, true);
        cloth.appendLink(c, a, stretch, true);
        cloth.appendFace(a, b, c, stretch);
    }
    auto* bend = cloth.appendMaterial();
    bend->m_kLST = .05;
    cloth.generateBendingConstraints(2, bend);
    cloth.m_cfg.piterations = 20;
    cloth.m_cfg.kDF = .5;
    cloth.m_cfg.kDP = .005;
    cloth.m_cfg.collisions = btSoftBody::fCollision::SDF_RS |
                             btSoftBody::fCollision::CL_SS | btSoftBody::fCollision::CL_SELF;
    cloth.getCollisionShape()->setMargin(settings[10]);
    cloth.generateClusters(0);
    cloth.setSelfCollision(true);
    world.addSoftBody(&cloth);

    const uint32_t version[] = {BT_BULLET_VERSION, sizeof(btScalar)};
    if (std::fwrite(version, sizeof(uint32_t), 2, stdout) != 2)
        return 3;
    std::vector<double> result(n * 6);
    auto record = [&] {
        return write_state(stdout, result, [&](size_t i, double* row) {
            const auto& node = cloth.m_nodes[i];
            for (int j = 0; j < 3; ++j) {
                row[j] = node.m_x[j];
                row[j + 3] = node.m_v[j];
            }
        });
    };
    bool valid = record();
    while (valid && read_input(input.xyz.data(), input.xyz.size())) {
        for (size_t i = 0; i < n; ++i)
            cloth.addForce(vector3(input.xyz.data() + 3 * i), i);
        valid = world.stepSimulation(settings[0], 0, settings[0]) == 1 && record();
    }
    world.removeSoftBody(&cloth);
    world.removeRigidBody(&body);
    return valid ? 0 : 3;
}
