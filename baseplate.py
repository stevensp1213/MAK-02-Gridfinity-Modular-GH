"""
Gridfinity Baseplate V1.1 (Rhino 9 / Grasshopper Python 3 Script Component)
==========================================================================
依官方 Gridfinity 規格（pitch = 42.0 mm, r = 4.0 mm）生成可調 nx x ny 底盤。
V1.1 更新：
  1. 磁鐵孔與螺絲孔已拆分為獨立下游電池（baseplate_magnets.py / baseplate_screws.py），
     本電池僅透過 solid_base_h 控制是否加厚實底以供下游開孔。
  2. 鏤空狀態下 bottom_chamfer 上限改為 2.20 mm（確保底緣平行斜壁水平厚度 >= 0.65 mm，
     避開 0.4 mm 噴嘴於 Bambu Studio 產生「懸空區域」警告）。

Grasshopper Inputs:
    preset          (int,   default=0)   : 預設格數切換 (0=自訂 nx*ny, 1=MUJI 10cm 2x7, 2=MUJI 15cm 3x7, 3=MUJI 25cm 5x7)
    nx              (int,   default=2)   : X 方向格數（preset=0 時生效）
    ny              (int,   default=2)   : Y 方向格數（preset=0 時生效）
    bottom_chamfer  (float, default=0.0) : 底部外圍 45 度倒角 (mm, 0=關閉; 鏤空上限 2.20, 實底上限 3.50)
    solid_base_h    (float, default=0.0) : 底部實心墊層厚度 (mm, 0=標準鏤空 4.65 mm; 開磁鐵/螺絲建議 >= 2.60)

Grasshopper Outputs:
    a               (Brep)               : 水密底盤實體
    info            (str)                : 尺寸、格數、倒角、壁厚與水密檢查資訊
"""

import math
import Rhino
import Rhino.Geometry as rg

preset = int(round(preset)) if preset is not None else 0
nx_in = max(1, int(round(nx))) if nx is not None else 2
ny_in = max(1, int(round(ny))) if ny is not None else 2
req_ch = max(0.0, float(bottom_chamfer)) if bottom_chamfer is not None else 0.0
solid_base_h = max(0.0, float(solid_base_h)) if solid_base_h is not None else 0.0

PRESETS = {
    1: (2, 7, "MUJI 10cm (2x7)"),
    2: (3, 7, "MUJI 15cm (3x7)"),
    3: (5, 7, "MUJI 25cm (5x7)"),
}

if preset in PRESETS:
    nx, ny, preset_label = PRESETS[preset]
else:
    nx, ny, preset_label = nx_in, ny_in, "Custom ({}x{})".format(nx_in, ny_in)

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


socket_h = 4.65
is_solid_base = solid_base_h > 1e-3
z_s0 = solid_base_h if is_solid_base else 0.0
total_h = z_s0 + socket_h

if is_solid_base:
    max_ch = min(3.50, total_h - 1.0)
else:
    # 鏤空底盤 z=0..0.70 之間內外斜壁平行，水平壁厚 = 2.85 - ch；
    # 限幅 2.20 mm 以確保壁厚 >= 0.65 mm（高於 0.4 mm 噴嘴 0.42 mm 線寬），避免懸空警告
    max_ch = 2.20

ch = min(req_ch, max_ch)
ch_clamped = req_ch > max_ch + 1e-6

# 頂部保留 0.10 mm 微邊，避免相鄰格之間形成零厚度刀口邊（non-manifold）
rim_inset = 0.10
socket_levels = [
    (z_s0 + 0.00, 2.85),
    (z_s0 + 0.70, 2.15),
    (z_s0 + 2.50, 2.15),
    (z_s0 + socket_h - rim_inset, rim_inset),
    (z_s0 + socket_h, rim_inset),
]

faces = []
socket_tops = []
socket_bots = []

for i in range(nx):
    for j in range(ny):
        cx = (i + 0.5) * pitch
        cy = (j + 0.5) * pitch
        s_crvs = []
        for z, inset in socket_levels:
            hw = 21.0 - inset
            r = max(0.1, 4.0 - inset)
            s_crvs.append(make_rect(cx - hw, cy - hw, cx + hw, cy + hw, z, r))
        faces.append(loft_open(s_crvs))
        socket_bots.append(s_crvs[0])
        socket_tops.append(s_crvs[-1])

if ch > 1e-3:
    outer_levels = [(0.0, ch), (ch, 0.0), (total_h, 0.0)]
else:
    outer_levels = [(0.0, 0.0), (total_h, 0.0)]

outer_crvs = []
for z, ins in outer_levels:
    r_out = max(0.1, 4.0 - ins)
    outer_crvs.append(
        make_rect(ins, ins, nx * pitch - ins, ny * pitch - ins, z, r_out)
    )

faces.append(loft_open(outer_crvs))
faces.append(cap_planar([outer_crvs[-1]] + socket_tops, tol))

if is_solid_base:
    faces.append(cap_planar([outer_crvs[0]], tol))
    for s_bot in socket_bots:
        faces.append(cap_planar([s_bot], tol))
else:
    faces.append(cap_planar([outer_crvs[0]] + socket_bots, tol))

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

outer_w = nx * pitch
outer_d = ny * pitch
is_solid = bool(solid and solid.IsSolid)
base_note = "{:.2f} mm (Solid)".format(z_s0) if is_solid_base else "0.00 mm (Hollow)"
if ch_clamped:
    ch_note = "{:.2f} mm (clamped from {:.2f})".format(ch, req_ch)
else:
    ch_note = "{:.2f} mm".format(ch)
if not is_solid_base:
    ch_note += " [bottom wall={:.2f} mm]".format(2.85 - ch)

info = (
    "Preset: {} | Grid: {}x{} | Outer: {:.2f} x {:.2f} x {:.2f} mm | "
    "Solid Base: {} | Bottom Chamfer: {} | IsSolid: {}"
).format(preset_label, nx, ny, outer_w, outer_d, total_h, base_note, ch_note, is_solid)
