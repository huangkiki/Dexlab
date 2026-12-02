// Keep the frozen mjbench network and arithmetic; the caller supplies native sensors.
#include "policy.h"
#include <memory>
#include <stdexcept>

struct Go1Policy {
  mjModel* model;
  mjData* data;
  policy::Policy network;
  explicit Go1Policy(const char* xml) {
    char error[1024]{};
    model = mj_loadXML(xml, nullptr, error, sizeof(error));
    if (!model) throw std::runtime_error(error);
    data = mj_makeData(model);
    mj_resetDataKeyframe(model, data, mj_name2id(model, mjOBJ_KEY, "init"));
    mj_forward(model, data);
    network.load(model);
  }
  ~Go1Policy() { mj_deleteData(data); mj_deleteModel(model); }
};
extern "C" void* go1_open(const char* xml) {
  try {
    auto state = std::make_unique<Go1Policy>(xml);
    if (state->model->nsensordata != 33 || state->model->nu != 12 ||
        state->network.decimation != 4 || !state->network.gain.empty() || state->network.frames) return nullptr;
    return state.release();
  } catch (const std::exception&) { return nullptr; }
}
extern "C" void go1_control(void* ptr, const double* sensors, double* targets) {
  auto& state = *static_cast<Go1Policy*>(ptr);
  mju_copy(state.data->sensordata, sensors, 33);
  state.network.control(state.model, state.data);
  mju_copy(targets, state.data->ctrl, 12);
}
extern "C" void go1_close(void* ptr) { delete static_cast<Go1Policy*>(ptr); }
