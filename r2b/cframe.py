# SPDX-License-Identifier: GPL-3.0-or-later
"""A minimal Roblox CFrame in plain Python (no Blender needed).

A CFrame is a position p and a 3x3 rotation r. Its 12 numbers are written in the same order as
Roblox's CFrame:GetComponents(): x, y, z, R00, R01, R02, R10, R11, R12, R20, R21, R22.
The example generator and the tests use this; the Blender importer uses mathutils instead.
"""
import math

IDENTITY_R = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


class CFrame:
    def __init__(self, p=(0.0, 0.0, 0.0), r=IDENTITY_R):
        self.p = tuple(float(v) for v in p)
        self.r = tuple(tuple(float(v) for v in row) for row in r)

    @staticmethod
    def from_components(c):
        if len(c) != 12:
            raise ValueError(f"a CFrame has 12 components, got {len(c)}")
        return CFrame(c[0:3], (c[3:6], c[6:9], c[9:12]))

    @staticmethod
    def angles(rx, ry, rz):
        """Roblox CFrame.Angles(rx, ry, rz) = Rx * Ry * Rz, angles in radians."""
        cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
        rx_ = CFrame(r=((1, 0, 0), (0, cx, -sx), (0, sx, cx)))
        ry_ = CFrame(r=((cy, 0, sy), (0, 1, 0), (-sy, 0, cy)))
        rz_ = CFrame(r=((cz, -sz, 0), (sz, cz, 0), (0, 0, 1)))
        return rx_ * ry_ * rz_

    @staticmethod
    def look_at(eye, target, up=(0.0, 1.0, 0.0)):
        """Roblox CFrame.lookAt: at eye, -Z (LookVector) pointing at target, +Y as close to up as possible."""
        f = _norm(_sub(target, eye))
        right = _norm(_cross(f, up))
        top = _cross(right, f)
        back = (-f[0], -f[1], -f[2])
        cols = (right, top, back)
        return CFrame(eye, tuple(tuple(cols[j][i] for j in range(3)) for i in range(3)))

    def __mul__(self, o):
        r = tuple(tuple(sum(self.r[i][k] * o.r[k][j] for k in range(3)) for j in range(3)) for i in range(3))
        p = tuple(self.p[i] + sum(self.r[i][k] * o.p[k] for k in range(3)) for i in range(3))
        return CFrame(p, r)

    def inverse(self):
        rt = tuple(tuple(self.r[j][i] for j in range(3)) for i in range(3))
        return CFrame(tuple(-sum(rt[i][k] * self.p[k] for k in range(3)) for i in range(3)), rt)

    def point(self, v):
        """Local point -> world point."""
        return tuple(self.p[i] + sum(self.r[i][k] * v[k] for k in range(3)) for i in range(3))

    def components(self, digits=6):
        return [round(v, digits) for v in (*self.p, *self.r[0], *self.r[1], *self.r[2])]

    def look_vector(self):
        return (-self.r[0][2], -self.r[1][2], -self.r[2][2])


def translation(x, y, z):
    return CFrame((x, y, z))


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _norm(v):
    n = math.sqrt(sum(x * x for x in v))
    if n == 0:
        raise ValueError("zero-length vector")
    return (v[0] / n, v[1] / n, v[2] / n)


def is_rotation(r, tol=1e-4):
    """True when r is orthonormal with determinant +1, within tol."""
    for i in range(3):
        for j in range(3):
            dot = sum(r[i][k] * r[j][k] for k in range(3))
            if abs(dot - (1.0 if i == j else 0.0)) > tol:
                return False
    det = (r[0][0] * (r[1][1] * r[2][2] - r[1][2] * r[2][1])
           - r[0][1] * (r[1][0] * r[2][2] - r[1][2] * r[2][0])
           + r[0][2] * (r[1][0] * r[2][1] - r[1][1] * r[2][0]))
    return abs(det - 1.0) <= tol
