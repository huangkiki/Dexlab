"""A tailored display surface supported by the recorded cloth triangles."""

from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageDraw
from scipy.interpolate import CubicSpline
from scipy.spatial import cKDTree
from shapely import constrained_delaunay_triangles
from shapely.geometry import Polygon


def shirt_outline():
    # Coordinates are metres on one garment panel. The tuck at the underarm
    # keeps the rounded contour within the native cloth even at abrupt corners.
    upper = np.array([
        (-.234, .0), (-.233, .103), (-.230, .138), (-.197, .139),
        (-.106, .136), (-.022, .138), (.052, .143), (.079, .143),
        (.094, .154), (.100, .183), (.107, .215), (.114, .224),
        (.126, .224), (.154, .220), (.181, .215), (.192, .208),
        (.211, .177), (.225, .141), (.226, .091), (.219, .078),
        (.191, .071), (.163, .052), (.145, .028), (.140, .0),
    ])
    contour = np.vstack([upper, upper[-2:0:-1] * [1., -1.], upper[:1]])
    arc = np.r_[0., np.cumsum(np.linalg.norm(np.diff(contour, axis=0), axis=1))]
    return CubicSpline(arc, contour, bc_type="periodic")(np.linspace(0., arc[-1], 361))


def subdivide(triangle):
    a, b, c = triangle
    ab, bc, ca = (a+b)/2, (b+c)/2, (c+a)/2
    return ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))


def normals(points, faces):
    points = np.asarray(points)
    tri = points[faces]
    cross = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    output = np.zeros_like(points)
    np.add.at(output, faces.ravel(), np.repeat(cross, 3, axis=0))
    return output / np.maximum(np.linalg.norm(output, axis=1, keepdims=True), 1e-12)


@dataclass
class DisplayGarment:
    xy: np.ndarray
    triangles: np.ndarray
    parent_vertices: np.ndarray
    weights: np.ndarray
    relief: np.ndarray
    outline: np.ndarray

    def deform(self, native, native_triangles):
        points = np.einsum("ni,nij->nj", self.weights, native[self.parent_vertices])
        support = normals(native, native_triangles)
        directions = np.einsum("ni,nij->nj", self.weights, support[self.parent_vertices])
        directions /= np.maximum(np.linalg.norm(directions, axis=1, keepdims=True), 1e-12)
        return points + self.relief[:, None] * directions


def build_display_garment(rest, native_triangles):
    outline = shirt_outline()
    polygon = Polygon(outline)
    if not polygon.is_valid:
        raise ValueError("The display outline must be a single valid panel")
    coordinates, faces, parents, weights = [], [], [], []
    welded = {}
    area = 0.
    for vertices in native_triangles:
        triangle = rest[vertices, :2]
        clipped = Polygon(triangle).intersection(polygon)
        if clipped.area <= 1e-12:
            continue
        area += clipped.area
        inv = np.linalg.inv((triangle[1:] - triangle[0]).T)
        for patch in constrained_delaunay_triangles(clipped).geoms:
            base = np.asarray(patch.exterior.coords)[:3]
            for first in subdivide(base):
                for points in subdivide(first):
                    face = []
                    for point in points:
                        key = tuple(np.round(point, 11))
                        if key not in welded:
                            welded[key] = len(coordinates)
                            coordinates.append(point)
                            parents.append(vertices)
                            bc = inv @ (point - triangle[0])
                            weights.append([1. - bc.sum(), *bc])
                        face.append(welded[key])
                    if len(set(face)) == 3:
                        faces.append(face)
    xy, faces, parents, weights = map(np.asarray, (coordinates, faces, parents, weights))
    sides = xy[faces]
    a, b = sides[:, 1] - sides[:, 0], sides[:, 2] - sides[:, 0]
    signed = a[:, 0]*b[:, 1] - a[:, 1]*b[:, 0]
    flips = signed < 0.
    faces[flips] = faces[flips, ::-1]
    if (not np.isclose(np.abs(signed).sum()/2, area, rtol=0., atol=1e-10)
            or area < .995 * polygon.area
            or weights.min() < -1e-9 or weights.max() > 1. + 1e-9
            or not np.allclose((weights[:, :, None] * rest[parents, :2]).sum(axis=1), xy,
                               rtol=0, atol=1e-10)):
        raise ValueError("The display garment left its recorded triangle support")
    x, y = xy.T
    distances = cKDTree(outline).query(xy)[0]
    hem = .00036 * np.exp(-((distances-.006)/.003)**2)
    collar = .00064 * np.exp(-((distances-.0035)/.004)**2) * (x > .135) * (abs(y) < .075)
    folds = .00086 * np.sin(102*y + 88*x + .5*np.sin(29*x))
    folds *= np.exp(-((x+.15)/.083)**2) * np.exp(-((y+.03)/.125)**2)
    folds += .00043 * np.sin(146*y - 67*x) * np.exp(-((x-.075)/.058)**2) * np.exp(-((abs(y)-.112)/.043)**2)
    relief = np.clip(.00052 + hem + collar + folds, .00004, .00165)
    return DisplayGarment(xy, faces, parents, weights, relief, outline)


def fabric_texture(path, outline):
    size = 1024
    py, px = np.mgrid[:size, :size]
    rng = np.random.default_rng(19)
    x, y = px/size, py/size
    weave = 3.2*np.sin(px*2*np.pi/3.7) + 2.7*np.sin(py*2*np.pi/4.15)
    weave += 3.4*np.sin(17*x + 4*y)*np.sin(14*y - 6*x) + rng.normal(0., 2., (size, size))
    texture = np.clip(np.array([73., 115., 131.]) + weave[..., None], 0, 255)
    image = Image.fromarray(texture.astype("uint8"))
    draw = ImageDraw.Draw(image)

    def pixels(points):
        xy = np.array(points).copy()
        xy = (xy + .24) / .48
        return list(map(tuple, (xy * [1., -1.] + [0., 1.]) * (size-1)))

    # Draw material-space stitching. The collar seam follows the rounded front.
    neck = outline[(outline[:,0] > .134) & (abs(outline[:,1]) < .085)]
    draw.line(pixels(neck), fill=(50, 85, 99), width=28, joint="curve")
    draw.line(pixels(neck + [-.0060, 0.]), fill=(94,130,143), width=3, joint="curve")
    draw.line(pixels(neck + [-.0081, 0.]), fill=(58,94,109), width=3, joint="curve")
    for sign in (-1., 1.):
        cuff = np.array([[.115, .213], [.135, .215], [.156, .212], [.176, .209],
                         [.188, .201]]) * [1., sign]
        draw.line(pixels(cuff), fill=(59,98,111), width=7, joint="curve")
        shoulder = np.array([[.105, .136], [.131, .145], [.176, .142], [.218, .133]]) * [1., sign]
        draw.line(pixels(shoulder), fill=(65,101,118), width=3, joint="curve")
        sleeve_front = shoulder[1:3] + [0., .002*sign]
        draw.line(pixels(sleeve_front), fill=(86,128,143), width=2)
    for x, color in [(-.223,(58,96,108)), (-.220,(90,129,142))]:
        draw.line(pixels([(x,-.130), (x,.130)]), fill=color, width=3)
    image.save(path)
