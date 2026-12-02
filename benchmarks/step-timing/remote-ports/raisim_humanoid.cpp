#include <algorithm>
#include <chrono>
#include <fstream>
#include <iostream>
#include <map>
#include <nlohmann/json.hpp>
#include <raisim/World.hpp>
#include <set>

using Json = nlohmann::json;
using Clock = std::chrono::steady_clock;

int main(int argc, char **argv) {
  if (argc != 6)
    return 2;
  Json out = {{"status", "blocked"},
              {"samples_us", Json::array()},
              {"trace", Json::array()}};
  try {
    const Json spec = Json::parse(std::ifstream(argv[2])),
               ref = Json::parse(std::ifstream(argv[4]));
    const auto names = ref["joints"].get<std::vector<std::string>>();
    const auto gears = ref["gears"].get<std::vector<double>>();
    std::ifstream input(argv[3], std::ios::binary | std::ios::ate);
    const auto size = size_t(input.tellg());
    if (size % (names.size() * sizeof(double)))
      throw std::runtime_error("Invalid control row count");
    std::vector<double> commands(size / sizeof(double));
    input.seekg(0);
    input.read(reinterpret_cast<char *>(commands.data()), size);
    const size_t steps = commands.size() / names.size();
    out["source_sha256"] = ref["scene_sha256"];
    out["control_sha256"] = ref["control_sha256"];
    out["steps"] = steps;
    out["dt"] = spec["dt"];
    std::map<int, Json> reference;
    for (auto &f : ref["frames"])
      reference[f["step"].get<int>()] = f;
    for (int repeat = 0; repeat < 4; ++repeat) {
      raisim::World world(argv[1]);
      world.setTimeStep(spec["dt"]);
      world.setSleepingEnabled(false);
      raisim::ArticulatedSystem *robot = nullptr;
      for (auto *obj : world.getObjList())
        if (obj->getObjectType() == raisim::ObjectType::ARTICULATED_SYSTEM) {
          auto *candidate = static_cast<raisim::ArticulatedSystem *>(obj);
          if (candidate->getDOF() >= 27)
            robot = candidate;
        }
      if (!robot)
        throw std::runtime_error("No single humanoid articulation returned");
      out["native_nv"] = robot->getDOF();
      out["native_nq"] = robot->getGeneralizedCoordinateDim();
      if (robot->getDOF() != 27 || spec["nv"] != 27)
        throw std::runtime_error(
            "Expected free-base humanoid with 21 scalar axes");
      const auto available = robot->getMovableJointNames();
      Eigen::VectorXd q = robot->getGeneralizedCoordinate().e(),
                      vel = Eigen::VectorXd::Zero(27);
      for (int i = 0; i < 7; ++i)
        q[i] = spec["qpos"][i];
      std::vector<size_t> axes;
      std::vector<std::string> sourceNames =
          spec["jname"].get<std::vector<std::string>>();
      for (const auto &name : names) {
        if (std::find(available.begin(), available.end(), name) ==
            available.end())
          throw std::runtime_error("Missing named input axis " + name);
        size_t vi = robot->getGeneralizedVelocityIndex(name);
        const auto it = std::find(sourceNames.begin(), sourceNames.end(), name);
        const auto qi =
            spec["qadr"].at(std::distance(sourceNames.begin(), it)).get<int>();
        q[vi + 1] = spec["qpos"].at(qi);
        axes.push_back(vi);
      }
      out["mapped_control_channels"] = axes;
      robot->setGeneralizedCoordinate(q);
      robot->setGeneralizedVelocity(vel);
      const auto sourceBodies = spec["bodies"].get<std::vector<std::string>>();
      const auto bodyNames = robot->getBodyNames();
      size_t torso = 0;
      double maxError = 0;
      for (size_t i = 0; i < sourceBodies.size(); ++i) {
        const auto it =
            std::find(bodyNames.begin(), bodyNames.end(), sourceBodies[i]);
        if (it == bodyNames.end())
          throw std::runtime_error("Missing named body " + sourceBodies[i]);
        const auto idx = std::distance(bodyNames.begin(), it);
        if (sourceBodies[i] == "torso")
          torso = idx;
        raisim::Vec<3> pos;
        robot->getPosition(idx, pos);
        double squared = 0;
        for (int k = 0; k < 3; ++k)
          squared += std::pow(pos[k] - spec["xyz"][i][k].get<double>(), 2);
        maxError = std::max(maxError, std::sqrt(squared));
      }
      out["max_origin_error_m"] = maxError;
      if (maxError > .0002)
        throw std::runtime_error("Initial named body origin mismatch");
      robot->setControlMode(raisim::ControlMode::FORCE_AND_TORQUE);
      Eigen::VectorXd force = Eigen::VectorXd::Zero(27);
      double usec = 0, contacts = 0;
      for (size_t i = 0; i < steps; ++i) {
        for (size_t j = 0; j < axes.size(); ++j)
          force[axes[j]] = commands[i * axes.size() + j] * gears[j];
        robot->setGeneralizedForce(force);
        auto start = Clock::now();
        world.integrate();
        usec += std::chrono::duration<double, std::micro>(Clock::now() - start)
                    .count();
        if (!repeat) {
          std::set<size_t> points;
          for (auto *o : world.getObjList())
            for (auto &c : o->getContacts())
              if (c.getDepth() <= 0)
                points.insert(c.getIndexContactProblem());
          contacts += points.size();
          if (reference.count(i + 1)) {
            raisim::Vec<3> pos;
            robot->getPosition(torso, pos);
            auto xyz =
                reference[i + 1]["torso_xyz_m"].get<std::vector<double>>();
            double gap = 0;
            for (int k = 0; k < 3; ++k)
              gap += std::pow(pos[k] - xyz[k], 2);
            out["trace"].push_back({{"step", i + 1},
                                    {"torso_xyz_m", {pos[0], pos[1], pos[2]}},
                                    {"reference_torso_xyz_m", xyz},
                                    {"gap_m", std::sqrt(gap)}});
          }
        }
      }
      if (!repeat)
        out["mean_contacts"] = contacts / steps;
      else
        out["samples_us"].push_back(usec / steps);
    }
    out["status"] = "approximate";
  } catch (const std::exception &e) {
    out["error"] = e.what();
  }
  std::ofstream(argv[5]) << out.dump(2) << "\n";
}
