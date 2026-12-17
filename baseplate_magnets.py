"""
Gridfinity Baseplate Magnets Mod V1.1 (Rhino 9 / Grasshopper Python 3 Script Component)
=======================================================================================
獨立底盤磁鐵開孔後處理電池，串接於 baseplate.py 下游（需於 baseplate.py 設定足夠之 solid_base_h）。
V1.1 更新：
  1. 依 Bambu Lab A1 實測圓孔收縮數據，將預設改為 Easy-Fit（fit_tol=0.50, depth_tol=0.20），
     確保普通原廠切片設定印出後可直接放入磁鐵不卡死；進階玩家可調低至 0.25~0.40 做緊配。
  2. 改用 locals().get(...) 安全讀取選配輸入端，未接齊選配端口亦不會報 NameError。

Grasshopper Inputs:
    bp_brep     (Brep)                 : 上游輸入的底盤 Brep（來自 baseplate.py）
    enable      (bool,  default=True)  : False 時原樣透傳 bp_brep
    size_preset (int,   default=1)     : 磁鐵預設規格 (Value List)
                                         0=自訂 (custom_d, custom_h)
                                         1=6x2 mm (Gridfinity 官方標準)
                                         2=6x3 mm
                                         3=5x2 mm
                                         4=5x3 mm
                                         5=8x2 mm
                                         6=8x3 mm
    custom_d    (float, default=6.0)   : 自訂磁鐵公稱直徑 (mm, size_preset=0 時生效)
    custom_h    (float, default=2.0)   : 自訂磁鐵公稱厚度 (mm, size_preset=0 時生效)
    fit_tol     (float, default=0.50)  : 列印孔徑放大公差 (mm, 預設 +0.50 Easy-Fit；緊配可調低)
    depth_tol   (float, default=0.20)  : 孔深餘裕公差 (mm, 預設 +0.20 確保磁鐵不凸出)

Grasshopper Outputs:
    a           (Brep)                 : 開孔後的水密底盤實體
    info        (str)                  : 開孔數量、實際孔徑/孔深與底板餘厚檢查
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


_in_brep = locals().get("bp_brep", None)
_in_enable = locals().get("enable", True)
_in_preset = locals().get("size_preset", 1)
_in_cd = locals().get("custom_d", 6.0)
_in_ch = locals().get("custom_h", 2.0)
_in_fit = locals().get("fit_tol", 0.50)
_in_depth = locals().get("depth_tol", 0.20)

enable = bool(_in_enable) if _in_enable is not None else True
size_preset = int(round(float(_in_preset))) if _in_preset is not None else 1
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
else:
    bbox = brep.GetBoundingBox(True)
    x0, x1 = bbox.Min.X, bbox.Max.X
    y0, y1 = bbox.Min.Y, bbox.Max.Y
    z0, z1 = bbox.Min.Z, bbox.Max.Z

    pitch = 42.0
    socket_h = 4.65
    z_socket_floor = z1 - socket_h
    avail_floor = z_socket_floor - z0
    min_req_floor = hole_h + 0.40

    if avail_floor < min_req_floor:
        a = brep
        info = (
            "Skipped: solid_base_h ({:.2f} mm) is too thin for {} "
            "(hole depth {:.2f} mm). Set baseplate solid_base_h >= {:.2f} mm."
        ).format(max(0.0, avail_floor), preset_label, hole_h, hole_h + 0.40)
    else:
        nx = max(1, int(round((x1 - x0) / pitch)))
        ny = max(1, int(round((y1 - y0) / pitch)))

        cutters = []
        corners = ((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0))
        for i in range(nx):
            for j in range(ny):
                cx = x0 + (i + 0.5) * pitch
                cy = y0 + (j + 0.5) * pitch
                for sx, sy in corners:
                    mx = cx + sx * 13.0
                    my = cy + sy * 13.0
                    plane = rg.Plane(
                        rg.Point3d(mx, my, z_socket_floor - hole_h),
                        rg.Vector3d.ZAxis,
                    )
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
        remain_bottom = avail_floor - hole_h
        info = (
            "Preset: {} | Hole: D={:.2f} x H={:.2f} mm (fit +{:.2f}) | Count: {} ({}x{} grid) | "
            "Remaining Bottom: {:.2f} mm | IsSolid: {}"
        ).format(
            preset_label,
            hole_d,
            hole_h,
            fit_tol,
            cut_count,
            nx,
            ny,
            remain_bottom,
            bool(out_brep and out_brep.IsSolid),
        )
