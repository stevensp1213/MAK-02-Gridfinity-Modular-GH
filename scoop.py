"""
Gridfinity Finger Scoop Mod V1.0 (Rhino 9 / Grasshopper Python 3 Script Component)
==================================================================================
後處理電池：於收納盒內壁底部加上 1/4 圓弧手指滑槽（Scoop），方便手指滑出細小零件。
嚴禁使用 FilletCurves，採用手動三點圓弧 + 封閉外殼裁切（防止滑槽穿出盒身外圓角），確保水密。

Grasshopper Inputs:
    bin_brep  (Brep)                 : 上游輸入的收納盒 Brep
    enable    (bool,  default=True)  : False 時原樣透傳 bin_brep
    wall      (float, default=1.2)   : 盒身側壁厚度 (mm, 需與 bin_body 一致)
    scoop_r   (float, default=12.0)  : 圓弧手指撈位半徑 (mm)
    side      (int,   default=0)     : 安裝邊位 (0=Front Y-, 1=Back Y+, 2=Left X-, 3=Right X+)

Grasshopper Outputs:
    a         (Brep)                 : 加入圓弧撈位後的水密實體
    info      (str)                  : 撈位方向、實際半徑與水密檢查資訊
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


def build_solid_from_profiles(c0, c1, join_tol, tolerance):
    parts = [loft_open([c0, c1]), cap_planar([c0], tolerance), cap_planar([c1], tolerance)]
    valid = [p for p in parts if p is not None]
    joined = rg.Brep.JoinBreps(valid, join_tol)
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


def scoop_profile_yz(x, y_wall, y_dir, z_fl, r, emb):
    y_emb = y_wall - y_dir * emb
    z_emb = z_fl - emb
    y_floor_end = y_wall + y_dir * r
    y_mid = y_wall + y_dir * (r * (1.0 - SQRT2_2))
    z_mid = z_fl + r * (1.0 - SQRT2_2)

    p0 = rg.Point3d(x, y_emb, z_emb)
    p1 = rg.Point3d(x, y_floor_end, z_emb)
    p2 = rg.Point3d(x, y_floor_end, z_fl)
    pm = rg.Point3d(x, y_mid, z_mid)
    p3 = rg.Point3d(x, y_wall, z_fl + r)
    p4 = rg.Point3d(x, y_emb, z_fl + r)

    pc = rg.PolyCurve()
    pc.Append(rg.LineCurve(p0, p1))
    pc.Append(rg.LineCurve(p1, p2))
    pc.Append(rg.ArcCurve(rg.Arc(p2, pm, p3)))
    pc.Append(rg.LineCurve(p3, p4))
    pc.Append(rg.LineCurve(p4, p0))
    pc.MakeClosed(1e-7)
    return pc


def scoop_profile_xz(y, x_wall, x_dir, z_fl, r, emb):
    x_emb = x_wall - x_dir * emb
    z_emb = z_fl - emb
    x_floor_end = x_wall + x_dir * r
    x_mid = x_wall + x_dir * (r * (1.0 - SQRT2_2))
    z_mid = z_fl + r * (1.0 - SQRT2_2)

    p0 = rg.Point3d(x_emb, y, z_emb)
    p1 = rg.Point3d(x_floor_end, y, z_emb)
    p2 = rg.Point3d(x_floor_end, y, z_fl)
    pm = rg.Point3d(x_mid, y, z_mid)
    p3 = rg.Point3d(x_wall, y, z_fl + r)
    p4 = rg.Point3d(x_emb, y, z_fl + r)

    pc = rg.PolyCurve()
    pc.Append(rg.LineCurve(p0, p1))
    pc.Append(rg.LineCurve(p1, p2))
    pc.Append(rg.ArcCurve(rg.Arc(p2, pm, p3)))
    pc.Append(rg.LineCurve(p3, p4))
    pc.Append(rg.LineCurve(p4, p0))
    pc.MakeClosed(1e-7)
    return pc


_in_brep = locals().get("bin_brep", None)
_in_enable = locals().get("enable", True)
_in_wall = locals().get("wall", 1.2)
_in_r = locals().get("scoop_r", 12.0)
_in_side = locals().get("side", 0)

enable = bool(_in_enable) if _in_enable is not None else True
wall = max(0.6, float(_in_wall)) if _in_wall is not None else 1.2
req_r = max(2.0, float(_in_r)) if _in_r is not None else 12.0
side = max(0, min(3, int(round(float(_in_side))))) if _in_side is not None else 0

doc = Rhino.RhinoDoc.ActiveDoc
tol = doc.ModelAbsoluteTolerance if doc else 0.001
if tol <= 0:
    tol = 0.001

brep = coerce_brep(_in_brep)

if brep is None:
    a = None
    info = "No valid input Brep (got: {}).".format(
        type(_in_brep).__name__ if _in_brep is not None else "None"
    )
elif not enable:
    a = brep
    info = "Bypassed (enable=False)."
else:
    bbox = brep.GetBoundingBox(True)
    x0, x1 = bbox.Min.X, bbox.Max.X
    y0, y1 = bbox.Min.Y, bbox.Max.Y
    z0, z1 = bbox.Min.Z, bbox.Max.Z

    iz_floor = z0 + 5.95
    inner_h = z1 - iz_floor
    inner_x = (x1 - x0) - 2.0 * wall
    inner_y = (y1 - y0) - 2.0 * wall
    inner_depth = inner_y if side in (0, 1) else inner_x

    max_r = min(inner_h - 1.5, inner_depth * 0.65)
    r = min(req_r, max_r)

    if inner_h < 4.0 or r < 2.0 or inner_x < 6.0 or inner_y < 6.0:
        a = brep
        info = "Skipped: bin cavity too small for scoop (inner_h={:.2f} mm).".format(inner_h)
    else:
        join_tol = max(tol * 5.0, 0.005)
        bool_tol = max(tol, 0.002)
        emb = 0.30

        side_names = {0: "Front (Y-)", 1: "Back (Y+)", 2: "Left (X-)", 3: "Right (X+)"}
        if side == 0:
            c0 = scoop_profile_yz(x0, y0 + wall, 1.0, iz_floor, r, emb)
            c1 = scoop_profile_yz(x1, y0 + wall, 1.0, iz_floor, r, emb)
        elif side == 1:
            c0 = scoop_profile_yz(x0, y1 - wall, -1.0, iz_floor, r, emb)
            c1 = scoop_profile_yz(x1, y1 - wall, -1.0, iz_floor, r, emb)
        elif side == 2:
            c0 = scoop_profile_xz(y0, x0 + wall, 1.0, iz_floor, r, emb)
            c1 = scoop_profile_xz(y1, x0 + wall, 1.0, iz_floor, r, emb)
        else:
            c0 = scoop_profile_xz(y0, x1 - wall, -1.0, iz_floor, r, emb)
            c1 = scoop_profile_xz(y1, x1 - wall, -1.0, iz_floor, r, emb)

        scoop_raw = build_solid_from_profiles(c0, c1, join_tol, tol)

        clip_bot = make_rect(x0 + 0.15, y0 + 0.15, x1 - 0.15, y1 - 0.15, z0 + 4.75, 3.85)
        clip_top = make_rect(x0 + 0.15, y0 + 0.15, x1 - 0.15, y1 - 0.15, z1 - 0.05, 3.85)
        safe_clip = build_solid_from_profiles(clip_bot, clip_top, join_tol, tol)

        out_brep = brep
        union_ok = False
        if scoop_raw is not None and safe_clip is not None:
            clipped = rg.Brep.CreateBooleanIntersection([scoop_raw], [safe_clip], bool_tol)
            if clipped and len(clipped) >= 1:
                scoop_solid = clipped[0]
                unioned = rg.Brep.CreateBooleanUnion([brep, scoop_solid], bool_tol)
                if unioned and len(unioned) == 1:
                    out_brep = unioned[0]
                    out_brep.MergeCoplanarFaces(bool_tol)
                    if not out_brep.IsSolid:
                        out_brep.Repair(join_tol * 2.0)
                        capped = out_brep.CapPlanarHoles(join_tol)
                        if capped:
                            out_brep = capped
                    if out_brep.SolidOrientation == rg.BrepSolidOrientation.Inward:
                        out_brep.Flip()
                    union_ok = True

        a = out_brep
        info = "Side: {} | Scoop R={:.2f} mm | UnionOK: {} | IsSolid: {}".format(
            side_names[side], r, union_ok, bool(out_brep and out_brep.IsSolid)
        )
