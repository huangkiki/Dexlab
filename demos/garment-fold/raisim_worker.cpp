// Use the SDK's cloth vertices, particle forces and native velocities.
#include <raisim/World.hpp>
#include "native_worker_io.hpp"

#include <cstdlib>
#include <numeric>
#include <unistd.h>

static raisim::Vec<3> vector3(const double* values) {
    return {values[0], values[1], values[2]};
}

int main() {
    GarmentInput input;
    if (!input.read())
        return 2;
    // Keep license and SDK diagnostic text out of the binary state channel.
    const int channel_fd = dup(STDOUT_FILENO);
    if (channel_fd < 0 || dup2(STDERR_FILENO, STDOUT_FILENO) < 0)
        return 3;
    FILE* channel = fdopen(channel_fd, "wb");
    if (channel == nullptr)
        return 3;
    const auto& settings = input.settings;
    if (const char* key = std::getenv("RAISIM_ACTIVATION_FILE"))
        raisim::World::setActivationKey(key);
    raisim::World world;
    world.setTimeStep(settings[0]);
    world.setGravity(vector3(settings + 1));
    world.setMaterialPairProp("default", "default", .5, 0., 0.);
    auto* table = world.addBox(2 * settings[7], 2 * settings[8], 2 * settings[9], 1.);
    table->setBodyType(raisim::BodyType::STATIC);
    table->setPosition(settings[4], settings[5], settings[6]);

    const size_t n = input.masses.size();
    std::vector<raisim::Vec<3>> points;
    std::vector<raisim::DeformableObject::Triangle> faces;
    for (size_t i = 0; i < n; ++i)
        points.push_back(vector3(input.xyz.data() + i * 3));
    for (size_t i = 0; i < input.faces.size(); i += 3)
        faces.push_back({unsigned(input.faces[i]), unsigned(input.faces[i+1]), unsigned(input.faces[i+2])});
    raisim::DeformableObject::Material material;
    material.totalMass = std::accumulate(input.masses.begin(), input.masses.end(), 0.);
    material.youngsModulus = 20000.;
    material.poissonRatio = 0.;
    material.thickness = .0005;
    material.bendStiffness = .0001;
    material.damping = .001;
    material.collisionRadius = settings[10];
    material.iterations = 10;
    material.selfCollision = true;
    auto* cloth = world.addDeformableCloth(points, faces, {}, material);
    for (size_t i = 0; i < n; ++i)
        if (std::abs(cloth->getMass(i) - input.masses[i]) > 1e-12)
            return 4;

    const uint32_t version[] = {2190, sizeof(double)};
    if (std::fwrite(version, sizeof(uint32_t), 2, channel) != 2)
        return 3;
    std::vector<double> result(n * 6);
    auto record = [&] {
        const auto& p = cloth->getPositions();
        const auto& v = cloth->getVelocities();
        return write_state(channel, result, [&](size_t i, double* row) {
            for (int j = 0; j < 3; ++j) {
                row[j] = p[i][j];
                row[j+3] = v[i][j];
            }
        });
    };
    bool valid = record();
    while (valid && read_input(input.xyz.data(), input.xyz.size())) {
        cloth->clearExternalForcesAndTorques();
        for (size_t i = 0; i < n; ++i)
            cloth->setExternalForce(i, vector3(input.xyz.data() + 3 * i));
        world.integrate();
        valid = record();
    }
    std::fclose(channel);
    return valid ? 0 : 3;
}
