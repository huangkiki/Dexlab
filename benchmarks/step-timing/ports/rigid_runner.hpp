// Drive telemetry and timing in separate runs of the frozen workload.
#pragma once
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <fstream>
#include <iostream>
#include <nlohmann/json.hpp>
#include <stdexcept>
#include <string>
#include <vector>

using Json = nlohmann::json;
using Vec = std::array<double, 3>;
using Quat = std::array<double, 4>;

template<class Scene>
int run(const int argc, char** argv) {
  if (argc != 3) throw std::runtime_error("expected a frozen primitive scene and output path");
  std::ifstream input(argv[1]);
  Json spec = Json::parse(input);
  const int steps = spec.at("steps");
  const double dt = spec.at("timestep_s");
  Json trace = Json::array(), samples = Json::array();
  for (int pass = 0; pass < 6; ++pass) {
    Scene scene(spec);
    if (pass == 0) {
      const auto start = scene.positions();
      double max_init_error = 0;
      size_t i = 0;
      for (const auto& b : spec.at("bodies")) {
        if (b["mass"] == 0) continue;
        const auto expected = b.at("position").get<Vec>();
        for (int k = 0; k < 3; ++k) max_init_error = std::max(max_init_error, std::abs(start.at(i)[k] - expected[k]));
        ++i;
      }
      if (i != start.size() || max_init_error > 1e-4) throw std::runtime_error("native initial positions do not match");
      auto witness = [&](int step) {
        const auto xyz = scene.positions();
        int displaced = 0;
        double min_z = 1e30;
        for (size_t b = 0; b < xyz.size(); ++b) {
          double distance = 0;
          for (int k = 0; k < 3; ++k) {
            if (!std::isfinite(xyz[b][k])) throw std::runtime_error("non-finite body position");
            distance += std::pow(xyz[b][k] - start[b][k], 2);
          }
          displaced += distance > 0.01;
          min_z = std::min(min_z, xyz[b][2]);
        }
        trace.push_back({{"step", step}, {"first_dynamic_xyz_m", xyz.at(0)}, {"bodies_displaced_over_0.1m", displaced},
                         {"minimum_body_z_m", min_z}, {"body_count", xyz.size()}});
      };
      witness(0);
      for (int n = 1; n <= steps; ++n) {
        scene.step(dt);
        if (n % std::max(1, steps / 10) == 0 || n == steps) witness(n);
      }
    } else {
      const auto start = std::chrono::steady_clock::now();
      for (int n = 0; n < steps; ++n) scene.step(dt);
      const auto end = std::chrono::steady_clock::now();
      samples.push_back(std::chrono::duration<double, std::micro>(end - start).count() / steps);
    }
  }
  std::ofstream output(argv[2]);
  output << Json{{"samples_us", samples}, {"trace", trace}, {"timing", "whole native step loop, synchronous, one scene"}}.dump(2);
  if (!output) throw std::runtime_error("failed to write readback");
  return 0;
}
