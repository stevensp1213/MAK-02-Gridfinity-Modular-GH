"""
Gridfinity Press-Fit & Over-Cap Lid V1.1 (Rhino 9 / Grasshopper Python 3 Script Component)
========================================================================================
獨立頂部防塵蓋，完全對應 bin_body.py (nx, ny, wall) 與 stacking_lip.py。
V1.1 更新：
  1. 新增 lid_style 模式切換，同時支援「內嵌壓蓋」與「外包冚蓋（Over-Cap）」。
     - lid_style = 0 : 內嵌壓蓋（配無唇邊平頂盒，向下相容 for_lip=False）
     - lid_style = 1 : 內嵌壓蓋（配堆疊唇邊盒，向下相容 for_lip=True）
     - lid_style = 2 : 外包套蓋／冚蓋（裙邊包住盒身外緣，不佔盒內空間）
  2. 全模式皆採「頂面朝下（z=0 貼列印床、裙邊朝上）」建構，於 Bambu Lab A1 可 100% 無支撐列印。
  3. 改用 locals().get(...) 安全讀取輸入端。

Grasshopper Inputs:
    nx             (int,   default=1)     : X 方向格數
    ny             (int,   default=1)     : Y 方向格數
    wall           (float, default=1.2)   : 對應盒身壁厚 (mm, 內嵌平頂或外包蓋壁厚使用)
    for_lip        (bool,  default=False) : （舊版相容，當未接 lid_style 時：False->0, True->1）
    lid_style      (int,   default=None)  : （選配）蓋型模式 (0=內嵌平頂, 1=內嵌唇邊, 2=外包套蓋/冚蓋)
    lid_clearance  (float, default=0.20)  : 單邊配合公差 (mm, 調整鬆緊度)
    top_t          (float, default=1.6)   : 蓋頂平板厚度 (mm)
    skirt_h        (float, default=2.4)   : 定位裙邊高度 (mm, 外包套蓋建議設 4.0~6.0 mm)
    handle_type    (int,   default=1)     : 提手類型 (0=純平無提手, 1=前緣拇指扣耳, 2=頂部凸起提把)
    handle_size    (float, default=18.0)  : 扣耳或提把寬度 (mm)

Grasshopper Outputs:
    a              (Brep)                 : 水密盒蓋實體（列印時直接將底面 z=0 貼床）
    info           (str)                  : 尺寸、蓋型模式、公差與水密檢查資訊
"""

import math
import Rhino
import Rhino.Geometry as rg

_in_nx = locals().get("nx", 1)
_in_ny = locals().get("ny", 1)
_in_wall = locals().get("wall", 1.2)
_in_for_lip = locals().get("for_lip", False)
_in_style = locals().get("lid_style", None)
_in_clr = locals().get("lid_clearance", 0.20)
_in_top_t = locals().get("top_t", 1.6)
_in_skirt_h = locals().get("skirt_h", 2.4)
_in_htype = locals().get("handle_type", 1)
_in_hsize = locals().get("handle_size", 18.0)

nx = max(1, int(round(float(_in_nx)))) if _in_nx is not None else 1
ny = max(1, int(round(float(_in_ny)))) if _in_ny is not None else 1
wall = max(0.6, float(_in_wall)) if _in_wall is not None else 1.2
for_lip = bool(_in_for_lip) if _in_for_lip is not None else False
if _in_style is not None:
    lid_style = max(0, min(2, int(round(float(_in_style)))))
else:
    lid_style = 1 if for_lip else 0
lid_clearance = max(0.0, float(_in_clr)) if _in_clr is not None else 0.20
top_t = max(0.8, float(_in_top_t)) if _in_top_t is not None else 1.6
skirt_h = max(0.8, float(_in_skirt_h)) if _in_skirt_h is not None else 2.4
handle_type = int(round(float(_in_htype))) if _in_htype is not None else 1
handle_size = max(8.0, float(_in_hsize)) if _in_hsize is not None else 18.0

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


def make_box_solid(x0, y0, x1, y1, z0, z1, r, join_tol, tolerance):
    c0 = make_rect(x0, y0, x1, y1, z0, r)
    c1 = make_rect(x0, y0, x1, y1, z1, r)
    parts = [loft_open([c0, c1]), cap_planar([c0], tolerance), cap_planar([c1], tolerance)]
    valid_parts = [p for p in parts if p is not None]
    joined = rg.Brep.JoinBreps(valid_parts, join_tol)
    if not joined:
        return None
    s = joined[0]
    if not s.IsSolid:
        s.Repair(join_tol * 2.0)
        capped = s.CapPlanarHoles(join_tol)
        if capped:
            s = capped
    if s.SolidOrientation == rg.BrepSolidOrientation.Inward:
        s.Flip()
    return s


W = nx * pitch
D = ny * pitch
lead = min(0.40, skirt_h * 0.35)

if lid_style == 2:
    # 外包套蓋／冚蓋（裙邊包住盒身外緣，不佔盒內空間）
    sk_t = max(1.2, wall)
    in_edge = -lid_clearance
    out_edge = in_edge - sk_t
    r_in = 4.0 + lid_clearance
    r_out = r_in + sk_t

    plate_bot = make_rect(out_edge, out_edge, W - out_edge, D - out_edge, 0.0, r_out)
    out_top = make_rect(out_edge, out_edge, W - out_edge, D - out_edge, top_t + skirt_h, r_out)

    in_bot = make_rect(in_edge, in_edge, W - in_edge, D - in_edge, top_t, r_in)
    in_mid = make_rect(in_edge, in_edge, W - in_edge, D - in_edge, top_t + skirt_h - lead, r_in)
    in_top = make_rect(
        in_edge - lead, in_edge - lead, W - in_edge + lead, D - in_edge + lead, top_t + skirt_h, r_in + lead
    )

    faces = [
        cap_planar([plate_bot], tol),
        loft_open([plate_bot, out_top]),
        cap_planar([out_top, in_top], tol),
        loft_open([in_bot, in_mid, in_top]),
        cap_planar([in_bot], tol),
    ]
    front_y = out_edge
    outer_w_disp = W - 2.0 * out_edge
    outer_d_disp = D - 2.0 * out_edge
    mode_label = "Outer Over-Cap (skirt_t={:.2f}, clr={:.2f})".format(sk_t, lid_clearance)
else:
    base_in = 2.05 if lid_style == 1 else wall
    sk_out = base_in + lid_clearance
    skirt_wall = 1.2
    sk_in = sk_out + skirt_wall
    hollow_skirt = (W - 2.0 * sk_in > 4.0) and (D - 2.0 * sk_in > 4.0)

    plate_bot = make_rect(0.0, 0.0, W, D, 0.0, 4.0)
    plate_top = make_rect(0.0, 0.0, W, D, top_t, 4.0)

    sk_out_levels = [
        (top_t, sk_out),
        (top_t + skirt_h - lead, sk_out),
        (top_t + skirt_h, sk_out + lead),
    ]
    sk_out_crvs = [
        make_rect(ins, ins, W - ins, D - ins, z, max(0.1, 4.0 - ins))
        for z, ins in sk_out_levels
    ]

    faces = [
        cap_planar([plate_bot], tol),
        loft_open([plate_bot, plate_top]),
        cap_planar([plate_top, sk_out_crvs[0]], tol),
        loft_open(sk_out_crvs),
    ]

    if hollow_skirt:
        r_in = max(0.1, 4.0 - sk_in)
        sk_in_bot = make_rect(sk_in, sk_in, W - sk_in, D - sk_in, top_t, r_in)
        sk_in_top = make_rect(sk_in, sk_in, W - sk_in, D - sk_in, top_t + skirt_h, r_in)
        faces.append(cap_planar([sk_in_bot], tol))
        faces.append(loft_open([sk_in_bot, sk_in_top]))
        faces.append(cap_planar([sk_out_crvs[-1], sk_in_top], tol))
    else:
        faces.append(cap_planar([sk_out_crvs[-1]], tol))

    front_y = 0.0
    outer_w_disp = W
    outer_d_disp = D
    if lid_style == 1:
        mode_label = "Inner Press-Fit (For Lip, sk_in={:.2f}, clr={:.2f})".format(sk_out, lid_clearance)
    else:
        mode_label = "Inner Press-Fit (Flat Top, sk_in={:.2f}, clr={:.2f})".format(sk_out, lid_clearance)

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

bool_tol = max(tol, 0.002)
handle_label = "Flat"
if solid is not None and handle_type == 1:
    tab_w = max(8.0, min(handle_size, W - 12.0))
    tx0 = 0.5 * (W - tab_w)
    tx1 = 0.5 * (W + tab_w)
    tab = make_box_solid(tx0, front_y - 6.0, tx1, front_y + 2.0, 0.0, top_t, 2.0, join_tol, tol)
    if tab is not None:
        unioned = rg.Brep.CreateBooleanUnion([solid, tab], bool_tol)
        if unioned and len(unioned) == 1:
            solid = unioned[0]
            solid.MergeCoplanarFaces(bool_tol)
    handle_label = "Front Pull Tab ({:.1f} mm)".format(tab_w)
elif solid is not None and handle_type == 2:
    bar_w = max(8.0, min(handle_size, W - 12.0))
    bx0 = 0.5 * (W - bar_w)
    bx1 = 0.5 * (W + bar_w)
    by0 = 0.5 * D - 2.0
    by1 = 0.5 * D + 2.0
    bar = make_box_solid(bx0, by0, bx1, by1, -8.0, 0.2, 1.5, join_tol, tol)
    if bar is not None:
        unioned = rg.Brep.CreateBooleanUnion([solid, bar], bool_tol)
        if unioned and len(unioned) == 1:
            solid = unioned[0]
            solid.MergeCoplanarFaces(bool_tol)
    handle_label = "Top Bar Handle ({:.1f} mm)".format(bar_w)

if solid:
    if not solid.IsSolid:
        solid.Repair(join_tol * 2.0)
        capped = solid.CapPlanarHoles(join_tol)
        if capped:
            solid = capped
    if solid.SolidOrientation == rg.BrepSolidOrientation.Inward:
        solid.Flip()

a = solid
info = (
    "Grid: {}x{} (Cap {:.1f}x{:.1f} mm) | Mode: {} | "
    "Handle: {} | Print Upside-Down (z=0 on bed) | IsSolid: {}"
).format(
    nx,
    ny,
    outer_w_disp,
    outer_d_disp,
    mode_label,
    handle_label,
    bool(solid and solid.IsSolid),
)
