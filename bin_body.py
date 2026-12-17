"""
Gridfinity Bin Body V2.2 (Rhino 9 / Grasshopper Python 3 Script Component)
========================================================================
已驗證水密基準碼（禁止使用 FilletCurves，固定底邊中點接縫與單向直線放樣）。

Grasshopper Inputs:
    nx        (int,   default=1)    : X 方向格數 (>= 1)
    ny        (int,   default=1)    : Y 方向格數 (>= 1)
    height_u  (float, default=3.0)  : 盒身高度 U 數（每 U = 7.0 mm，不含 4.75 mm 插腳）
    clearance (float, default=0.30) : 僅縮細底部插腳的配合公差 (mm)
    hollow    (bool,  default=True) : True=中空收納盒, False=實心塊
    wall      (float, default=1.2)  : 側壁厚度 (mm)

Grasshopper Outputs:
    a         (Brep)                : 水密收納盒本體實體
"""

import math
import Rhino
import Rhino.Geometry as rg

nx = max(1, int(round(nx))) if nx is not None else 1
ny = max(1, int(round(ny))) if ny is not None else 1
height_u = max(0.5, float(height_u)) if height_u is not None else 3.0
c = max(0.0, float(clearance)) if clearance is not None else 0.30
hollow = bool(hollow) if hollow is not None else True
wall = float(wall) if wall is not None else 1.2

body_c = 0.0
pure_inner_h = False

doc = Rhino.RhinoDoc.ActiveDoc
tol = doc.ModelAbsoluteTolerance if doc else 0.001
if tol <= 0:
    tol = 0.001

pitch = 42.0
SQRT2_2 = math.sqrt(2.0) * 0.5


def make_rect(x0, y0, x1, y1, z, r):
    w = x1 - x0
    h = y1 - y0
    r = max(0.0, min(r, w * 0.48, h * 0.48))
    xm = 0.5 * (x0 + x1)
    pc = rg.PolyCurve()

    if r <= 1e-4:
        pts = [
            rg.Point3d(xm, y0, z),
            rg.Point3d(x1, y0, z),
            rg.Point3d(x1, y1, z),
            rg.Point3d(x0, y1, z),
            rg.Point3d(x0, y0, z),
            rg.Point3d(xm, y0, z),
        ]
        for k in range(len(pts) - 1):
            pc.Append(rg.LineCurve(pts[k], pts[k + 1]))
    else:
        d = r * (1.0 - SQRT2_2)
        p_start = rg.Point3d(xm, y0, z)
        p_br1 = rg.Point3d(x1 - r, y0, z)
        p_brm = rg.Point3d(x1 - d, y0 + d, z)
        p_br2 = rg.Point3d(x1, y0 + r, z)

        p_tr1 = rg.Point3d(x1, y1 - r, z)
        p_trm = rg.Point3d(x1 - d, y1 - d, z)
        p_tr2 = rg.Point3d(x1 - r, y1, z)

        p_tl1 = rg.Point3d(x0 + r, y1, z)
        p_tlm = rg.Point3d(x0 + d, y1 - d, z)
        p_tl2 = rg.Point3d(x0, y1 - r, z)

        p_bl1 = rg.Point3d(x0, y0 + r, z)
        p_blm = rg.Point3d(x0 + d, y0 + d, z)
        p_bl2 = rg.Point3d(x0 + r, y0, z)

        pc.Append(rg.LineCurve(p_start, p_br1))
        pc.Append(rg.ArcCurve(rg.Arc(p_br1, p_brm, p_br2)))
        pc.Append(rg.LineCurve(p_br2, p_tr1))
        pc.Append(rg.ArcCurve(rg.Arc(p_tr1, p_trm, p_tr2)))
        pc.Append(rg.LineCurve(p_tr2, p_tl1))
        pc.Append(rg.ArcCurve(rg.Arc(p_tl1, p_tlm, p_tl2)))
        pc.Append(rg.LineCurve(p_tl2, p_bl1))
        pc.Append(rg.ArcCurve(rg.Arc(p_bl1, p_blm, p_bl2)))
        pc.Append(rg.LineCurve(p_bl2, p_start))

    pc.MakeClosed(1e-7)
    return pc


def loft_open(curves):
    res = rg.Brep.CreateFromLoft(
        curves, rg.Point3d.Unset, rg.Point3d.Unset, rg.LoftType.Straight, False
    )
    return res[0] if res else None


def cap_planar(curves, tolerance):
    res = rg.Brep.CreatePlanarBreps(curves, tolerance)
    return res[0] if res else None


z_join = 4.75
floor_h = 1.20
total_h = (z_join + floor_h + height_u * 7.0) if pure_inner_h else (z_join + height_u * 7.0)

faces = []
foot_tops = []

top_inset = max(0.0, body_c + 0.05 - c)
foot_levels = [
    (0.00, 2.95),
    (0.80, 2.15),
    (2.60, 2.15),
    (z_join, top_inset),
]
for i in range(nx):
    for j in range(ny):
        cx = (i + 0.5) * pitch
        cy = (j + 0.5) * pitch
        f_crvs = []
        for z, inset in foot_levels:
            hw = 21.0 - c - inset
            r = max(0.1, 4.0 - c - inset)
            f_crvs.append(make_rect(cx - hw, cy - hw, cx + hw, cy + hw, z, r))
        faces.append(loft_open(f_crvs))
        faces.append(cap_planar([f_crvs[0]], tol))
        foot_tops.append(f_crvs[-1])

r_body = max(0.1, 4.0 - body_c)
b_bot = make_rect(body_c, body_c, nx * pitch - body_c, ny * pitch - body_c, z_join, r_body)
b_top = make_rect(body_c, body_c, nx * pitch - body_c, ny * pitch - body_c, total_h, r_body)

faces.append(cap_planar([b_bot] + foot_tops, tol))
faces.append(loft_open([b_bot, b_top]))

if hollow and wall > 0 and total_h > z_join + floor_h + 0.3:
    ins = body_c + wall
    in_z0 = z_join + floor_h
    r_in = max(0.1, 4.0 - ins)
    in_bot = make_rect(ins, ins, nx * pitch - ins, ny * pitch - ins, in_z0, r_in)
    in_top = make_rect(ins, ins, nx * pitch - ins, ny * pitch - ins, total_h, r_in)
    faces.append(cap_planar([b_top, in_top], tol))
    faces.append(loft_open([in_bot, in_top]))
    faces.append(cap_planar([in_bot], tol))
else:
    faces.append(cap_planar([b_top], tol))

valid = [f for f in faces if f is not None]
join_tol = max(tol * 5.0, 0.005)
joined = rg.Brep.JoinBreps(valid, join_tol)
solid = joined[0] if joined else None
if solid:
    if not solid.IsSolid:
        solid.Repair(join_tol * 2.0)
        capped = solid.CapPlanarHoles(join_tol)
        if capped:
            solid = capped
    if solid.SolidOrientation == rg.BrepSolidOrientation.Inward:
        solid.Flip()

a = solid
