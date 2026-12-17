"""
Gridfinity Stacking Lip Mod V1.0 (Rhino 9 / Grasshopper Python 3 Script Component)
===================================================================================
後處理電池：依官方 Gridfinity 規格於收納盒頂部加上標準堆疊唇邊（高 +4.40 mm），
內側底部自帶 45 度無支撐過渡斜面，頂緣保留 0.50 mm 寬度以相容 0.4 mm 噴嘴不產生懸空或薄壁警告。
全面採用 make_rect() + Straight Loft + CreatePlanarBreps 建面，並附帶 enable 旁路開關。

Grasshopper Inputs:
    bin_brep       (Brep)                 : 上游輸入的收納盒 Brep
    enable         (bool,  default=True)  : False 時原樣透傳 bin_brep
    wall           (float, default=1.2)   : 盒身側壁厚度 (mm, 需與 bin_body 一致)
    lip_clearance  (float, default=0.0)   : 唇邊內緣微調擴大公差 (mm, 預設 0.0 依標準配合)

Grasshopper Outputs:
    a              (Brep)                 : 加上堆疊唇邊後的水密實體
    info           (str)                  : 最終總高、唇邊尺寸與水密檢查資訊
"""

import math
import Rhino
import Rhino.Geometry as rg

try:
    import rhinoscriptsyntax as rs
except Exception:
    rs = None


def coerce_brep(obj):
    if obj is None:
        return None
    if isinstance(obj, rg.Brep):
        return obj
    if hasattr(obj, "Value") and isinstance(obj.Value, rg.Brep):
        return obj.Value
    if isinstance(obj, rg.GeometryBase):
        b = rg.Brep.TryConvertBrep(obj)
        if b is not None:
            return b
    if rs is not None:
        try:
            b = rs.coercebrep(obj)
            if isinstance(b, rg.Brep):
                return b
        except Exception:
            pass
    return None


enable = bool(enable) if enable is not None else True
wall = max(0.6, float(wall)) if wall is not None else 1.2
lip_clearance = max(-0.2, float(lip_clearance)) if lip_clearance is not None else 0.0

doc = Rhino.RhinoDoc.ActiveDoc
tol = doc.ModelAbsoluteTolerance if doc else 0.001
if tol <= 0:
    tol = 0.001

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


brep = coerce_brep(bin_brep)

if brep is None:
    a = None
    info = "No valid input Brep (got: {}).".format(type(bin_brep).__name__ if bin_brep is not None else "None")
elif not enable:
    a = brep
    info = "Bypassed (enable=False)."
else:
    bbox = brep.GetBoundingBox(True)
    x0, x1 = bbox.Min.X, bbox.Max.X
    y0, y1 = bbox.Min.Y, bbox.Max.Y
    z0, z1 = bbox.Min.Z, bbox.Max.Z

    lip_h = 4.40
    in_shelf = max(wall + 0.20, 2.75 - lip_clearance)
    in_vert = max(wall, 2.05 - lip_clearance)
    support_h = max(0.40, in_shelf - wall)
    z_bot = z1 - support_h
    z_top = z1 + lip_h
    in_embed = max(0.20, wall - 0.05)

    inner_levels = [
        (z_bot, in_embed),
        (z1 + 0.00, in_shelf),
        (z1 + 0.70, in_vert),
        (z1 + 2.85, in_vert),
        (z_top, 0.50),
    ]

    out_bot = make_rect(x0, y0, x1, y1, z_bot, 4.0)
    out_top = make_rect(x0, y0, x1, y1, z_top, 4.0)

    in_crvs = []
    for z, ins in inner_levels:
        r_in = max(0.1, 4.0 - ins)
        in_crvs.append(make_rect(x0 + ins, y0 + ins, x1 - ins, y1 - ins, z, r_in))

    faces = [
        loft_open([out_bot, out_top]),
        loft_open(in_crvs),
        cap_planar([out_top, in_crvs[-1]], tol),
        cap_planar([out_bot, in_crvs[0]], tol),
    ]

    valid = [f for f in faces if f is not None]
    join_tol = max(tol * 5.0, 0.005)
    joined = rg.Brep.JoinBreps(valid, join_tol)
    lip_solid = joined[0] if joined else None

    if lip_solid:
        if not lip_solid.IsSolid:
            lip_solid.Repair(join_tol * 2.0)
            capped = lip_solid.CapPlanarHoles(join_tol)
            if capped:
                lip_solid = capped
        if lip_solid.SolidOrientation == rg.BrepSolidOrientation.Inward:
            lip_solid.Flip()

    out_brep = brep
    union_ok = False
    if lip_solid is not None and lip_solid.IsSolid:
        unioned = rg.Brep.CreateBooleanUnion([brep, lip_solid], tol)
        if unioned and len(unioned) == 1:
            out_brep = unioned[0]
            union_ok = True
        elif unioned and len(unioned) > 1:
            out_brep = unioned[0]
            union_ok = True

        if union_ok:
            out_brep.MergeCoplanarFaces(tol)
            if not out_brep.IsSolid:
                out_brep.Repair(join_tol * 2.0)
                capped = out_brep.CapPlanarHoles(join_tol)
                if capped:
                    out_brep = capped
            if out_brep.SolidOrientation == rg.BrepSolidOrientation.Inward:
                out_brep.Flip()

    a = out_brep
    info = (
        "Lip Added: +{:.2f} mm (Total H={:.2f} mm) | Inner Opening Inset={:.2f} mm | "
        "UnionOK: {} | IsSolid: {}"
    ).format(
        lip_h,
        (z_top - z0),
        in_vert,
        union_ok,
        bool(out_brep and out_brep.IsSolid),
    )
