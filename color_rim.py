"""
Gridfinity Color Rim V2.0 (Rhino 9 / Grasshopper Python 3 Script Component)
==========================================================================
支援 1 至 4 色水平分帶切割（對應 Bambu Lab AMS 4 槽位），由頂部往下依序切出各色帶與主體，
避免串接兩顆舊版電池造成資料樹巢狀與頂環誤切問題。
V2.0 相容原有 V1 接線（僅接 bin_brep, rim_h 時預設為 2 色），並附帶選配 enable 與 p1..p4 獨立輸出。

Grasshopper Inputs:
    bin_brep     (Brep)                : 上游輸入的收納盒 Brep
    enable       (bool,  default=True) : （選配）False 時原樣透傳 bin_brep
    color_count  (int,   default=2)    : （選配）分色數量 1~4（1=不切, 2=雙色, 3=三色, 4=四色）
    rim_h        (float, default=1.6)  : 頂部第 1 色邊高度 (mm)
    band2_h      (float, default=3.0)  : （選配）由頂往下第 2 色帶高度 (mm, color_count>=3 生效)
    band3_h      (float, default=3.0)  : （選配）由頂往下第 3 色帶高度 (mm, color_count>=4 生效)

Grasshopper Outputs:
    a            (list[Brep] | Brep)   : 由下而上排序之水密實體清單（[主體, ..., 頂部色邊]）
    info         (str)                 : （選配）各刀位高度、實際分色件數與水密檢查資訊
    p1..p4       (Brep | None)         : （選配）第 1~4 色獨立輸出端，方便接不同 Colour Swatch 預覽
"""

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


def nudge_cut_z(target_z, horiz_zs):
    z = target_z
    for hz in horiz_zs:
        if abs(hz - z) < 0.025:
            z -= 0.035
    return z


_in_brep = locals().get("bin_brep", None)
_in_enable = locals().get("enable", True)
_in_count = locals().get("color_count", 2)
_in_rim_h = locals().get("rim_h", 1.6)
_in_band2_h = locals().get("band2_h", 3.0)
_in_band3_h = locals().get("band3_h", 3.0)

enable = bool(_in_enable) if _in_enable is not None else True
color_count = max(1, min(4, int(round(float(_in_count))))) if _in_count is not None else 2
rim_h = max(0.0, float(_in_rim_h)) if _in_rim_h is not None else 1.6
band2_h = max(0.0, float(_in_band2_h)) if _in_band2_h is not None else 3.0
band3_h = max(0.0, float(_in_band3_h)) if _in_band3_h is not None else 3.0

doc = Rhino.RhinoDoc.ActiveDoc
tol = doc.ModelAbsoluteTolerance if doc else 0.001
if tol <= 0:
    tol = 0.001

brep = coerce_brep(_in_brep)
p1 = None
p2 = None
p3 = None
p4 = None

if brep is None:
    a = None
    info = "No valid input Brep (got: {}).".format(
        type(_in_brep).__name__ if _in_brep is not None else "None"
    )
elif not enable or color_count <= 1:
    a = brep
    p1 = brep
    info = "Bypassed (enable={}, color_count={}).".format(enable, color_count)
else:
    bbox = brep.GetBoundingBox(True)
    x0, x1 = bbox.Min.X, bbox.Max.X
    y0, y1 = bbox.Min.Y, bbox.Max.Y
    z0, z1 = bbox.Min.Z, bbox.Max.Z

    # 收集現有水平面高度（如內腔底板、隔板頂面），避開共面切割誤差
    horiz_zs = []
    for face in brep.Faces:
        fb = face.GetBoundingBox(True)
        if abs(fb.Max.Z - fb.Min.Z) < 1e-4:
            horiz_zs.append(fb.Min.Z)

    # 確保所有切割均高於內腔底板（z0 + 5.95）
    min_cut_z = z0 + 6.20
    req_heights = [rim_h]
    if color_count >= 3:
        req_heights.append(band2_h)
    if color_count >= 4:
        req_heights.append(band3_h)

    cuts = []
    curr_top = z1
    for bh in req_heights:
        if bh <= 0.15:
            continue
        cand_z = nudge_cut_z(curr_top - bh, horiz_zs)
        if cand_z > min_cut_z and cand_z < curr_top - 0.25:
            cuts.append(cand_z)
            curr_top = cand_z

    if not cuts:
        a = brep
        p1 = brep
        info = "No valid cut planes above z={:.2f} mm (model height={:.2f} mm).".format(
            min_cut_z, z1 - z0
        )
    else:
        cuts.sort()
        pad = 10.0
        z_bounds = [z0 - pad] + cuts + [z1 + pad]

        bool_tol = max(tol, 0.002)
        join_tol = max(tol * 5.0, 0.005)
        out_parts = []
        split_ok = True

        for idx in range(len(z_bounds) - 1):
            zb0 = z_bounds[idx]
            zb1 = z_bounds[idx + 1]
            slab = rg.Box(
                rg.Plane.WorldXY,
                rg.Interval(x0 - pad, x1 + pad),
                rg.Interval(y0 - pad, y1 + pad),
                rg.Interval(zb0, zb1),
            ).ToBrep()

            res = rg.Brep.CreateBooleanIntersection([brep], [slab], bool_tol)
            if not res or len(res) != 1:
                split_ok = False
                break

            part = res[0]
            if part is None or not part.IsValid:
                split_ok = False
                break

            part.MergeCoplanarFaces(bool_tol)
            if not part.IsSolid:
                part.Repair(join_tol * 2.0)
                capped = part.CapPlanarHoles(join_tol)
                if capped:
                    part = capped
            if part.SolidOrientation == rg.BrepSolidOrientation.Inward:
                part.Flip()
            if not part.IsValid or not part.IsSolid:
                split_ok = False
                break

            out_parts.append(part)

        if split_ok and len(out_parts) == len(cuts) + 1:
            a = out_parts
            if len(out_parts) >= 1:
                p1 = out_parts[0]
            if len(out_parts) >= 2:
                p2 = out_parts[1]
            if len(out_parts) >= 3:
                p3 = out_parts[2]
            if len(out_parts) >= 4:
                p4 = out_parts[3]
            cut_str = ", ".join("{:.2f}".format(c - z0) for c in cuts)
            info = "Split OK into {} colors | Cuts (rel z): [{}] mm | AllSolid: True".format(
                len(out_parts), cut_str
            )
        else:
            a = brep
            p1 = brep
            info = "Boolean split failed; returned original Brep."
