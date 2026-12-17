"""
Gridfinity Bin Magnets Mod V1.0 (Rhino 9 / Grasshopper Python 3 Script Component)
=================================================================================
後處理電池：於收納盒底部插腳開出磁鐵孔（向下開口），對應底座磁鐵並支援 Easy-Fit 預設與單盒最外四角模式。
串接於 bin_body.py 下游，附帶 enable 旁路開關與安全厚度檢查（避免打穿 z0 + 5.95 mm 內腔底板）。

Grasshopper Inputs:
    bin_brep     (Brep)                 : 上游輸入的收納盒 Brep
    enable       (bool,  default=True)  : False 時原樣透傳 bin_brep
    size_preset  (int,   default=1)     : 磁鐵預設規格 (Value List)
                                          0=自訂 (custom_d, custom_h)
                                          1=6x2 mm (Gridfinity 官方標準)
                                          2=6x3 mm
                                          3=5x2 mm
                                          4=5x3 mm
                                          5=8x2 mm
                                          6=8x3 mm
    layout       (int,   default=0)     : 開孔分布 (0=每格四角全開, 1=僅整個盒最外四角)
    custom_d     (float, default=6.0)   : 自訂磁鐵公稱直徑 (mm, size_preset=0 時生效)
    custom_h     (float, default=2.0)   : 自訂磁鐵公稱厚度 (mm, size_preset=0 時生效)
    fit_tol      (float, default=0.50)  : 列印孔徑放大公差 (mm, 預設 +0.50 Easy-Fit；緊配可調低)
    depth_tol    (float, default=0.20)  : 孔深餘裕公差 (mm, 預設 +0.20)

Grasshopper Outputs:
    a            (Brep)                 : 開孔後的水密收納盒實體
    info         (str)                  : 開孔數量、孔徑/孔深與內底餘厚檢查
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


_in_brep = locals().get("bin_brep", None)
_in_enable = locals().get("enable", True)
_in_preset = locals().get("size_preset", 1)
_in_layout = locals().get("layout", 0)
_in_cd = locals().get("custom_d", 6.0)
_in_ch = locals().get("custom_h", 2.0)
_in_fit = locals().get("fit_tol", 0.50)
_in_depth = locals().get("depth_tol", 0.20)

enable = bool(_in_enable) if _in_enable is not None else True
size_preset = int(round(float(_in_preset))) if _in_preset is not None else 1
layout = int(round(float(_in_layout))) if _in_layout is not None else 0
custom_d = max(1.0, float(_in_cd)) if _in_cd is not None else 6.0
custom_h = max(0.5, float(_in_ch)) if _in_ch is not None else 2.0
fit_tol = max(0.0, float(_in_fit)) if _in_fit is not None else 0.50
depth_tol = max(0.0, float(_in_depth)) if _in_depth is not None else 0.20

MAGNET_PRESETS = {
    1: (6.0, 2.0, "6x2 mm (Official)"),
    2: (6.0, 3.0, "6x3 mm"),
    3: (5.0, 2.0, "5x2 mm"),
    4: (5.0, 3.0, "5x3 mm"),
    5: (8.0, 2.0, "8x2 mm"),
    6: (8.0, 3.0, "8x3 mm"),
}

if size_preset in MAGNET_PRESETS:
    nom_d, nom_h, preset_label = MAGNET_PRESETS[size_preset]
else:
    nom_d, nom_h = custom_d, custom_h
    preset_label = "Custom ({:.2f}x{:.2f} mm)".format(nom_d, nom_h)

hole_d = nom_d + fit_tol
hole_h = nom_h + depth_tol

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
elif hole_h > 4.80:
    a = brep
    info = (
        "Skipped: hole depth ({:.2f} mm) exceeds safe bin foot roof limit (4.80 mm)."
    ).format(hole_h)
else:
    bbox = brep.GetBoundingBox(True)
    x0, x1 = bbox.Min.X, bbox.Max.X
    y0, y1 = bbox.Min.Y, bbox.Max.Y
    z0 = bbox.Min.Z

    pitch = 42.0
    nx = max(1, int(round((x1 - x0) / pitch)))
    ny = max(1, int(round((y1 - y0) / pitch)))

    pts = []
    if layout == 1:
        pts = [
            (x0 + 8.0, y0 + 8.0),
            (x1 - 8.0, y0 + 8.0),
            (x1 - 8.0, y1 - 8.0),
            (x0 + 8.0, y1 - 8.0),
        ]
        layout_label = "Outer 4 Corners"
    else:
        corners = ((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0))
        for i in range(nx):
            for j in range(ny):
                cx = x0 + (i + 0.5) * pitch
                cy = y0 + (j + 0.5) * pitch
                for sx, sy in corners:
                    pts.append((cx + sx * 13.0, cy + sy * 13.0))
        layout_label = "All Cells ({}x{})".format(nx, ny)

    cutters = []
    for mx, my in pts:
        plane = rg.Plane(rg.Point3d(mx, my, z0 - 0.5), rg.Vector3d.ZAxis)
        cyl = rg.Cylinder(rg.Circle(plane, 0.5 * hole_d), hole_h + 0.5)
        c_brep = cyl.ToBrep(True, True)
        if c_brep is not None:
            if c_brep.SolidOrientation == rg.BrepSolidOrientation.Inward:
                c_brep.Flip()
            cutters.append(c_brep)

    out_brep = brep
    cut_count = 0
    if cutters:
        bool_tol = max(tol, 0.002)
        diffed = rg.Brep.CreateBooleanDifference([brep], cutters, bool_tol)
        if diffed and len(diffed) == 1:
            out_brep = diffed[0]
            cut_count = len(cutters)
        else:
            curr = brep
            for c_brep in cutters:
                step = rg.Brep.CreateBooleanDifference([curr], [c_brep], bool_tol)
                if step and len(step) == 1:
                    curr = step[0]
                    cut_count += 1
            out_brep = curr

        out_brep.MergeCoplanarFaces(bool_tol)
        join_tol = max(tol * 5.0, 0.005)
        if not out_brep.IsSolid:
            out_brep.Repair(join_tol * 2.0)
            capped = out_brep.CapPlanarHoles(join_tol)
            if capped:
                out_brep = capped
        if out_brep.SolidOrientation == rg.BrepSolidOrientation.Inward:
            out_brep.Flip()

    a = out_brep
    roof_remain = 5.95 - hole_h
    info = (
        "Preset: {} | Layout: {} | Hole: D={:.2f} x H={:.2f} mm (fit +{:.2f}) | "
        "Count: {} | Floor Above Magnet: {:.2f} mm | IsSolid: {}"
    ).format(
        preset_label,
        layout_label,
        hole_d,
        hole_h,
        fit_tol,
        cut_count,
        roof_remain,
        bool(out_brep and out_brep.IsSolid),
    )
