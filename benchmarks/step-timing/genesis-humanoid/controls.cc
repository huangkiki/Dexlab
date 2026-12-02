// Generate the exact fixed control stream using the frozen upstream implementation.
// Include the unmodified runner via -I<upstream>/runner.
#define main upstream_testspeed_main
#include "testspeed.cc"
#undef main

int main(int argc, char** argv) {
  if (argc != 4) return 2;
  char error[1024]{};
  mjModel* model = mj_loadXML(argv[1], nullptr, error, sizeof(error));
  if (!model) {
    std::fprintf(stderr, "%s\n", error);
    return 1;
  }
  const int key = mj_name2id(model, mjOBJ_KEY, "test");
  const int steps = std::stoi(argv[2]);
  const auto control = CtrlNoise(model, steps, 0.01, 0.1, key);
  auto* output = std::fopen(argv[3], "wb");
  if (!output) return 1;
  const bool complete = std::fwrite(control.data(), sizeof(mjtNum), control.size(), output) == control.size();
  const int closed = std::fclose(output);
  mj_deleteModel(model);
  return complete && closed == 0 ? 0 : 1;
}
