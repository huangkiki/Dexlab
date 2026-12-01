# Isaac Sim tabletop source

`oak-table.usdc` is the unmodified **Rectangular Oak Dining Table**, USDCraft-10K case `R099_01`, from NVIDIA's Apache-2.0 dataset for Isaac Sim. It is a generated asset, with no physical table measured by DexLab.

- [USDCraft-10K and Apache-2.0 license](https://huggingface.co/datasets/nvidia/USDCraft-10K)
- [Pinned asset package and manifest](https://huggingface.co/datasets/nvidia/USDCraft-10K/tree/d4abf76754be6d6def5b08f5a001afb1aee9a8e2/rigid/kitchen_dining/R099_dining_table/01_rectangular_oak_dining_table)
- USD SHA-256 `ac2007bbef473a6d69e653afc17581ca3ee2e90c820d6bb66b168d6508e70c66`

The common physics fixture is a box measured from the original tabletop collider's world-space bounds. The Isaac Sim asset is reused as a scene reference in OpenUSD.

## Replay table texture

`table-diffuse.jpg` is the original 1K diffuse map from **Wood Table 001** by Dimitrios Savva and Rico Cilliers under CC0. The OVRTX replay applies it to the original table geometry. [Poly Haven](https://polyhaven.com/a/wood_table_001)

- SHA-256 `460dd08d240f4a1f02982415048c3c5c200f385db212da18dc7e2df68bf4d0be`
