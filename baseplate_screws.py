"""
Gridfinity Baseplate Screw Holes Mod V1.1 (Rhino 9 / Grasshopper Python 3 Script Component)
===========================================================================================
獨立底盤螺絲安裝孔後處理電池，可串接於 baseplate.py 或 baseplate_magnets.py 下游。
V1.1 更新：
  1. 依 Bambu Lab A1 實測圓孔與錐面收縮數據改為 Easy-Fit 預設直徑，防止螺絲頭卡在上方突出。
  2. 沉頭（Countersunk）上方新增 0.40 mm 垂直沉入段（Sub-flush），確保螺絲頭完全低於底盤插槽面不刮盒底。
  3. 圓頭沉孔（Counterbore）加深以容納標準 DIN 912 內六角杯頭（M3 頭高 3.0 mm / M4 頭高 4.0 mm）。
  4. 改用 locals().get(...) 安全讀取輸入端。

Grasshopper Inputs:
    bp_brep       (Brep)                 : 上游輸入的底盤 Brep
    enable        (bool,  default=True)  : False 時原樣透傳 bp_brep
    screw_preset  (int,   default=1)     : 螺絲規格預設 (Value List)
                                           0=自訂 (shank_d, head_d, head_h, countersunk)
                                           1=M3 沉頭 Countersunk Easy-Fit (3.6 / 7.0 / 2.2) [需 solid_base_h>=2.60]
                                           2=M3 圓頭 Counterbore Easy-Fit (3.6 / 6.6 / 3.2) [需 solid_base_h>=3.80]
                                           3=M4 沉頭 Countersunk Easy-Fit (4.6 / 9.0 / 2.8) [需 solid_base_h>=3.20]
                                           4=M4 圓頭 Counterbore Easy-Fit (4.6 / 8.2 / 4.2) [需 solid_base_h>=4.80]
    pattern       (int,   default=0)     : 孔位分布模式 (Value List)
                                           0=每格中心（可與四角磁鐵共存）
                                           1=僅外圍四角落格中心
                                           2=每格四角 ±13.0 mm（無磁鐵時適用）
    shank_d       (float, default=3.6)   : 螺桿通孔直徑 (mm, screw_preset=0 時生效)
    head_d        (float, default=7.0)   : 螺絲頭沉孔直徑 (mm, screw_preset=0 時生效)
    head_h        (float, default=2.2)   : 螺絲頭沉孔總深度 (mm, screw_preset=0 時生效)
    countersunk   (bool,  default=True)  : True=斜錐沉頭+0.4mm平沉, False=平底圓柱沉孔 (screw_preset=0 時生效)

Grasshopper Outputs:
    a             (Brep)                 : 開孔後的水密底盤實體
    info          (str)                  : 螺絲規格、孔數與底板餘厚檢查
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


def make_countersunk_cutter(cx, cy, z_floor, shank_diam, head_diam, head_depth, join_tol):
    # 頂端保留最多 0.40 mm 垂直沉入段（sub-flush），抵消 FDM 錐面收縮並確保螺絲頭不突出
    sub_flush = min(0.40, head_depth * 0.25)
    c_bot = rg.Circle(
        rg.Plane(rg.Point3d(cx, cy, z_floor - head_depth), rg.Vector3d.ZAxis),
        0.5 * shank_diam,
    ).ToNurbsCurve()
    c_mid = rg.Circle(
        rg.Plane(rg.Point3d(cx, cy, z_floor - sub_flush), rg.Vector3d.ZAxis),
        0.5 * head_diam,
    ).ToNurbsCurve()
    c_top = rg.Circle(
        rg.Plane(rg.Point3d(cx, cy, z_floor + 0.5), rg.Vector3d.ZAxis),
        0.5 * head_diam,
    ).ToNurbsCurve()

    lofts = rg.Brep.CreateFromLoft(
        [c_bot, c_mid, c_top],
        rg.Point3d.Unset,
        rg.Point3d.Unset,
        rg.LoftType.Straight,
        False,
    )
    if not lofts:
        return None
    cap_bot = rg.Brep.CreatePlanarBreps([c_bot], join_tol)
    cap_top = rg.Brep.CreatePlanarBreps([c_top], join_tol)
    parts = [lofts[0]]
    if cap_bot:
        parts.append(cap_bot[0])
    if cap_top:
        parts.append(cap_top[0])
    joined = rg.Brep.JoinBreps(parts, join_tol)
    if not joined:
        return None
    solid = joined[0]
    if not solid.IsSolid:
        solid.Repair(join_tol * 2.0)
        capped = solid.CapPlanarHoles(join_tol)
        if capped:
            solid = capped
    if solid.SolidOrientation == rg.BrepSolidOrientation.Inward:
        solid.Flip()
    return solid


_in_brep = locals().get("bp_brep", None)
_in_enable = locals().get("enable", True)
_in_preset = locals().get("screw_preset", 1)
_in_pattern = locals().get("pattern", 0)
_in_shank = locals().get("shank_d", 3.6)
_in_head_d = locals().get("head_d", 7.0)
_in_head_h = locals().get("head_h", 2.2)
_in_cs = locals().get("countersunk", True)

enable = bool(_in_enable) if _in_enable is not None else True
screw_preset = int(round(float(_in_preset))) if _in_preset is not None else 1
pattern = int(round(float(_in_pattern))) if _in_pattern is not None else 0
custom_shank = max(1.0, float(_in_shank)) if _in_shank is not None else 3.6
custom_head_d = max(1.5, float(_in_head_d)) if _in_head_d is not None else 7.0
custom_head_h = max(0.4, float(_in_head_h)) if _in_head_h is not None else 2.2
custom_cs = bool(_in_cs) if _in_cs is not None else True

SCREW_PRESETS = {
    1: (3.6, 7.0, 2.2, True, "M3 Countersunk (Easy-Fit)"),
    2: (3.6, 6.6, 3.2, False, "M3 Counterbore (Easy-Fit)"),
    3: (4.6, 9.0, 2.8, True, "M4 Countersunk (Easy-Fit)"),
    4: (4.6, 8.2, 4.2, False, "M4 Counterbore (Easy-Fit)"),
}

if screw_preset in SCREW_PRESETS:
    sh_d, hd_d, hd_h, is_cs, preset_label = SCREW_PRESETS[screw_preset]
else:
    sh_d = custom_shank
    hd_d = max(custom_head_d, sh_d + 0.4)
    hd_h = custom_head_h
    is_cs = custom_cs
    preset_label = "Custom ({})".format("CS" if is_cs else "CB")

hd_d = max(hd_d, sh_d + 0.4)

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
    min_req_floor = hd_h + (0.40 if is_cs else 0.60)

    if avail_floor < min_req_floor:
        a = brep
        info = (
            "Skipped: solid_base_h ({:.2f} mm) is too thin for {} "
            "(head_h {:.2f} mm). Set baseplate solid_base_h >= {:.2f} mm."
        ).format(max(0.0, avail_floor), preset_label, hd_h, min_req_floor)
    else:
        nx = max(1, int(round((x1 - x0) / pitch)))
        ny = max(1, int(round((y1 - y0) / pitch)))

        pts = []
        if pattern == 1:
            corner_cells = sorted(
                set([(0, 0), (nx - 1, 0), (0, ny - 1), (nx - 1, ny - 1)])
            )
            for i, j in corner_cells:
                pts.append((x0 + (i + 0.5) * pitch, y0 + (j + 0.5) * pitch))
            pat_label = "Outer 4 Corner Cells"
        elif pattern == 2:
            corners = ((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0))
            for i in range(nx):
                for j in range(ny):
                    cx = x0 + (i + 0.5) * pitch
                    cy = y0 + (j + 0.5) * pitch
                    for sx, sy in corners:
                        pts.append((cx + sx * 13.0, cy + sy * 13.0))
            pat_label = "Cell Corners (±13 mm)"
        else:
            for i in range(nx):
                for j in range(ny):
                    pts.append((x0 + (i + 0.5) * pitch, y0 + (j + 0.5) * pitch))
            pat_label = "Cell Center"

        join_tol = max(tol * 5.0, 0.005)
        shank_cutters = []
        head_cutters = []

        for sx, sy in pts:
            sh_plane = rg.Plane(
                rg.Point3d(sx, sy, z0 - 0.5), rg.Vector3d.ZAxis
            )
            sh_cyl = rg.Cylinder(
                rg.Circle(sh_plane, 0.5 * sh_d),
                (z_socket_floor - z0) + 1.0,
            ).ToBrep(True, True)
            if sh_cyl is not None:
                if sh_cyl.SolidOrientation == rg.BrepSolidOrientation.Inward:
                    sh_cyl.Flip()
                shank_cutters.append(sh_cyl)

            if is_cs:
                hd_brep = make_countersunk_cutter(
                    sx, sy, z_socket_floor, sh_d, hd_d, hd_h, join_tol
                )
            else:
                hd_plane = rg.Plane(
                    rg.Point3d(sx, sy, z_socket_floor - hd_h),
                    rg.Vector3d.ZAxis,
                )
                hd_brep = rg.Cylinder(
                    rg.Circle(hd_plane, 0.5 * hd_d), hd_h + 0.5
                ).ToBrep(True, True)
            if hd_brep is not None:
                if hd_brep.SolidOrientation == rg.BrepSolidOrientation.Inward:
                    hd_brep.Flip()
                head_cutters.append(hd_brep)

        out_brep = brep
        bool_tol = max(tol, 0.002)
        for group in (shank_cutters, head_cutters):
            if not group:
                continue
            diffed = rg.Brep.CreateBooleanDifference([out_brep], group, bool_tol)
            if diffed and len(diffed) == 1:
                out_brep = diffed[0]
            else:
                curr = out_brep
                for c_brep in group:
                    step = rg.Brep.CreateBooleanDifference([curr], [c_brep], bool_tol)
                    if step and len(step) == 1:
                        curr = step[0]
                out_brep = curr

        out_brep.MergeCoplanarFaces(bool_tol)
        if not out_brep.IsSolid:
            out_brep.Repair(join_tol * 2.0)
            capped = out_brep.CapPlanarHoles(join_tol)
            if capped:
                out_brep = capped
        if out_brep.SolidOrientation == rg.BrepSolidOrientation.Inward:
            out_brep.Flip()

        a = out_brep
        info = (
            "Preset: {} | Pattern: {} | Screws: {} | "
            "Shank D={:.2f}, Head D={:.2f}x{:.2f} mm | Floor={:.2f} mm | IsSolid: {}"
        ).format(
            preset_label,
            pat_label,
            len(pts),
            sh_d,
            hd_d,
            hd_h,
            avail_floor,
            bool(out_brep and out_brep.IsSolid),
        )
