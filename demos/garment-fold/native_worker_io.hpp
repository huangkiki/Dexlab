#pragma once

#include <cmath>
#include <cstdint>
#include <cstdio>
#include <vector>

template <class T>
bool read_input(T* data, size_t n) {
    return std::fread(data, sizeof(T), n, stdin) == n;
}

struct GarmentInput {
    double settings[11]; // dt, gravity, table center, table half size, collision margin.
    std::vector<double> xyz, masses;
    std::vector<int32_t> faces;

    bool read() {
        uint32_t counts[2];
        if (!read_input(counts, 2) || !read_input(settings, 11) || counts[0] == 0 || counts[1] == 0)
            return false;
        xyz.resize(counts[0] * 3);
        masses.resize(counts[0]);
        faces.resize(counts[1] * 3);
        return read_input(xyz.data(), xyz.size()) && read_input(masses.data(), masses.size())
            && read_input(faces.data(), faces.size());
    }
};

template <class Observe>
bool write_state(FILE* stream, std::vector<double>& result, Observe observe) {
    for (size_t i = 0; i < result.size() / 6; ++i)
        observe(i, result.data() + i * 6);
    for (const auto value : result)
        if (!std::isfinite(value))
            return false;
    return std::fwrite(result.data(), sizeof(double), result.size(), stream) == result.size()
        && std::fflush(stream) == 0;
}
