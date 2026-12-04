"""Structured 2D P1 triangular finite-element meshes and graph coloring."""

from __future__ import annotations

from dataclasses import dataclass
import numpy as np


@dataclass(frozen=True)
class TriMesh2D:
    """2D linear triangular mesh with precomputed rest kinematics and lumped masses."""

    rest_pos: np.ndarray        # (N, 2) float64
    tris: np.ndarray            # (E, 3) int64 (counter-clockwise)
    areas: np.ndarray           # (E,) float64 rest area > 0
    volumes: np.ndarray         # (E,) float64 = areas * thickness
    dm_inv: np.ndarray          # (E, 2, 2) float64 inverse rest-shape matrices
    grad_ops: np.ndarray        # (E, 2, 3) float64 discrete gradient per element
    masses: np.ndarray          # (N,) float64 lumped nodal masses
    thickness: float
    density: float
    nx: int
    ny: int
    width: float
    height: float
    colors: tuple[np.ndarray, ...]  # Graph-coloring vertex buckets for VBD

    @property
    def n_verts(self) -> int:
        return int(self.rest_pos.shape[0])

    @property
    def n_tris(self) -> int:
        return int(self.tris.shape[0])


def build_rect_tri_mesh(
    width: float,
    height: float,
    nx: int,
    ny: int,
    density: float = 1100.0,
    thickness: float = 0.02,
    origin: tuple[float, float] = (0.0, 0.0),
) -> TriMesh2D:
    """Build a symmetric alternating-diagonal triangular mesh over [x0, x0+W] x [y0, y0+H].

    Alternating diagonals avoid directional mesh bias in bending and uniaxial tests.
    """
    x0, y0 = origin
    xs = np.linspace(x0, x0 + width, nx + 1, dtype=np.float64)
    ys = np.linspace(y0, y0 + height, ny + 1, dtype=np.float64)
    grid_x, grid_y = np.meshgrid(xs, ys, indexing="xy")
    rest_pos = np.stack([grid_x.ravel(), grid_y.ravel()], axis=1)

    def vid(ix: int, iy: int) -> int:
        return iy * (nx + 1) + ix

    tris_list: list[tuple[int, int, int]] = []
    for iy in range(ny):
        for ix in range(nx):
            v00 = vid(ix, iy)
            v10 = vid(ix + 1, iy)
            v01 = vid(ix, iy + 1)
            v11 = vid(ix + 1, iy + 1)
            if (ix + iy) % 2 == 0:
                tris_list.append((v00, v10, v11))
                tris_list.append((v00, v11, v01))
            else:
                tris_list.append((v00, v10, v01))
                tris_list.append((v10, v11, v01))

    tris = np.asarray(tris_list, dtype=np.int64)
    n_tris = tris.shape[0]
    n_verts = rest_pos.shape[0]

    p0 = rest_pos[tris[:, 0]]
    p1 = rest_pos[tris[:, 1]]
    p2 = rest_pos[tris[:, 2]]
    e1 = p1 - p0
    e2 = p2 - p0

    # Dm columns are [e1, e2]
    dm = np.stack([e1, e2], axis=2)  # (E, 2, 2)
    det_dm = dm[:, 0, 0] * dm[:, 1, 1] - dm[:, 0, 1] * dm[:, 1, 0]
    if np.any(det_dm <= 0.0):
        raise ValueError("Degenerate or inverted rest triangle encountered.")
    areas = 0.5 * det_dm
    volumes = areas * thickness
    dm_inv = np.linalg.inv(dm)  # (E, 2, 2)

    # Grad operator G_e = Dm_inv^T @ [[-1, 1, 0], [-1, 0, 1]] in R^{2x3}
    diff_mat = np.array([[-1.0, 1.0, 0.0], [-1.0, 0.0, 1.0]], dtype=np.float64)
    grad_ops = np.einsum("eji,jk->eik", dm_inv, diff_mat)  # (E, 2, 3)

    masses = np.zeros(n_verts, dtype=np.float64)
    tri_mass = (volumes * density) / 3.0
    np.add.at(masses, tris[:, 0], tri_mass)
    np.add.at(masses, tris[:, 1], tri_mass)
    np.add.at(masses, tris[:, 2], tri_mass)

    # Greedy graph coloring on mesh adjacency (at most 4 colors for regular triangulated grid)
    adj: list[set[int]] = [set() for _ in range(n_verts)]
    for a, b, c in tris:
        adj[a].update((b, c))
        adj[b].update((a, c))
        adj[c].update((a, b))

    vertex_color = np.full(n_verts, -1, dtype=np.int64)
    for v in range(n_verts):
        used = {vertex_color[u] for u in adj[v] if vertex_color[u] >= 0}
        c_idx = 0
        while c_idx in used:
            c_idx += 1
        vertex_color[v] = c_idx
    n_colors = int(vertex_color.max()) + 1
    colors = tuple(np.nonzero(vertex_color == c)[0].astype(np.int64) for c in range(n_colors))

    return TriMesh2D(
        rest_pos=rest_pos,
        tris=tris,
        areas=areas,
        volumes=volumes,
        dm_inv=dm_inv,
        grad_ops=grad_ops,
        masses=masses,
        thickness=thickness,
        density=density,
        nx=nx,
        ny=ny,
        width=width,
        height=height,
        colors=colors,
    )
