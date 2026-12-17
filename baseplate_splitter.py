"""
Gridfinity Baseplate Splitter & Dovetail Joiner V1.0 (Rhino 9 / Grasshopper Python 3)
======================================================================================
將大尺寸底盤（如超過 A1 256 mm 熱床嘅 MUJI 2x7 / 3x7 / 5x7）沿格線一分為二，並解決兩塊獨立底盤
並排時因 FDM 外壁膨脹（Bulge）導致跨縫合拼收納盒過緊或對不齊嘅問題。
串接於 baseplate.py -> baseplate_magnets.py -> baseplate_screws.py 最末端。

核心設計：
  1. 接縫讓位（seam_gap，預設 0.24 mm = 每邊內縮 0.12 mm）：吸收 FDM 外壁膨脹與象腳，
     確保兩塊拼接後跨縫格距依然精準維持 42.00 mm，跨縫收納盒順暢插入。
  2. 每格中心對位燕尾榫（Dovetail）：避開每格四角 ±13 mm 磁鐵與中心螺絲，將兩半精準鎖齊防錯位。

Grasshopper Inputs:
    bp_brep          (Brep)                 : 上游輸入的底盤 Brep
    enable           (bool,  default=True)  : False 時原樣透傳 bp_brep
    split_axis       (int,   default=0)     : 切割方向 (0=沿 X 軸左右切開, 1=沿 Y 軸前後切開)
    split_cell       (int,   default=0)     : 切在第幾格後 (0=自動平分 n//2，例如 7 格切成 3+4)
    enable_dovetail  (bool,  default=True)  : 開啟燕尾榫扣合（False=僅做讓位平切）
    seam_gap         (float, default=0.24)  : 接縫總讓位量 (mm, 每側削去 0.5*seam_gap 抵消印製膨脹)
    joint_tol        (float, default=0.20)  : 燕尾榫公母配合間隙 (mm, Easy-Fit 預設；緊配可調 0.12~0.15)
    preview_gap      (float, default=6.0)   : Part B 預覽拉開距離 (mm, 方便檢視與分件匯出；0=合體檢視)

Grasshopper Outputs:
    a                (list[Brep] | Brep)    : [part_a, part_b] 實體清單
    part_a           (Brep)                 : A 件（帶凸榫）
    part_b           (Brep)                 : B 件（帶凹槽，依 preview_gap 拉開）
    info             (str)                  : 格數切法、讓位量、榫頭模式與水密檢查資訊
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


def make_dovetail_solid(pts_xy, z0, z1, join_tol, tolerance):
    def make_poly(z):
        pc = rg.PolyCurve()
        for k in range(len(pts_xy)):
            x_a, y_a = pts_xy[k]
            x_b, y_b = pts_xy[(k + 1) % len(pts_xy)]
            pc.Append(rg.LineCurve(rg.Point3d(x_a, y_a, z), rg.Point3d(x_b, y_b, z)))
        pc.MakeClosed(1e-7)
        return pc

    c0 = make_poly(z0)
    c1 = make_poly(z1)
    lofts = rg.Brep.CreateFromLoft(
        [c0, c1], rg.Point3d.Unset, rg.Point3d.Unset, rg.LoftType.Straight, False
    )
    if not lofts:
        return None
    cap0 = rg.Brep.CreatePlanarBreps([c0], tolerance)
    cap1 = rg.Brep.CreatePlanarBreps([c1], tolerance)
    parts = [lofts[0]]
    if cap0:
        parts.append(cap0[0])
    if cap1:
        parts.append(cap1[0])
    joined = rg.Brep.JoinBreps(parts, join_tol)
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


def finalize_brep(b, bool_tol, join_tol):
    if b is None:
        return None
    b.MergeCoplanarFaces(bool_tol)
    if not b.IsSolid:
        b.Repair(join_tol * 2.0)
        capped = b.CapPlanarHoles(join_tol)
        if capped:
            b = capped
    if b.SolidOrientation == rg.BrepSolidOrientation.Inward:
        b.Flip()
    return b


_in_brep = locals().get("bp_brep", None)
_in_enable = locals().get("enable", True)
_in_axis = locals().get("split_axis", 0)
_in_cell = locals().get("split_cell", 0)
_in_dt = locals().get("enable_dovetail", True)
_in_seam = locals().get("seam_gap", 0.24)
_in_jtol = locals().get("joint_tol", 0.20)
_in_pgap = locals().get("preview_gap", 6.0)

enable = bool(_in_enable) if _in_enable is not None else True
split_axis = 1 if (_in_axis is not None and int(round(float(_in_axis))) == 1) else 0
req_cell = int(round(float(_in_cell))) if _in_cell is not None else 0
enable_dovetail = bool(_in_dt) if _in_dt is not None else True
seam_gap = max(0.0, float(_in_seam)) if _in_seam is not None else 0.24
joint_tol = max(0.05, float(_in_jtol)) if _in_jtol is not None else 0.20
preview_gap = max(0.0, float(_in_pgap)) if _in_pgap is not None else 6.0

doc = Rhino.RhinoDoc.ActiveDoc
tol = doc.ModelAbsoluteTolerance if doc else 0.001
if tol <= 0:
    tol = 0.001

brep = coerce_brep(_in_brep)
part_a = None
part_b = None

if brep is None:
    a = None
    info = "No valid input Brep (got: {}).".format(
        type(_in_brep).__name__ if _in_brep is not None else "None"
    )
elif not enable:
    a = brep
    part_a = brep
    info = "Bypassed (enable=False)."
else:
    bbox = brep.GetBoundingBox(True)
    x0, x1 = bbox.Min.X, bbox.Max.X
    y0, y1 = bbox.Min.Y, bbox.Max.Y
    z0, z1 = bbox.Min.Z, bbox.Max.Z

    pitch = 42.0
    nx = max(1, int(round((x1 - x0) / pitch)))
    ny = max(1, int(round((y1 - y0) / pitch)))

    n_axis = nx if split_axis == 0 else ny
    n_other = ny if split_axis == 0 else nx

    if n_axis < 2:
        a = brep
        part_a = brep
        info = "Skipped: grid only has 1 cell along split axis ({}x{}).".format(nx, ny)
    else:
        split_idx = (n_axis // 2) if req_cell <= 0 else max(1, min(n_axis - 1, req_cell))

        # 避開 baseplate.py 頂緣 0.10 mm 微邊共面，防止布林切割產生退化面
        seam_half = 0.5 * seam_gap
        if 0.085 <= seam_half <= 0.115:
            seam_half = 0.12

        pad = 10.0
        bool_tol = max(tol, 0.002)
        join_tol = max(tol * 5.0, 0.005)

        if split_axis == 0:
            c_split = x0 + split_idx * pitch
            box_a = rg.Box(
                rg.Plane.WorldXY,
                rg.Interval(x0 - pad, c_split - seam_half),
                rg.Interval(y0 - pad, y1 + pad),
                rg.Interval(z0 - pad, z1 + pad),
            ).ToBrep()
            box_b = rg.Box(
                rg.Plane.WorldXY,
                rg.Interval(c_split + seam_half, x1 + pad),
                rg.Interval(y0 - pad, y1 + pad),
                rg.Interval(z0 - pad, z1 + pad),
            ).ToBrep()
        else:
            c_split = y0 + split_idx * pitch
            box_a = rg.Box(
                rg.Plane.WorldXY,
                rg.Interval(x0 - pad, x1 + pad),
                rg.Interval(y0 - pad, c_split - seam_half),
                rg.Interval(z0 - pad, z1 + pad),
            ).ToBrep()
            box_b = rg.Box(
                rg.Plane.WorldXY,
                rg.Interval(x0 - pad, x1 + pad),
                rg.Interval(c_split + seam_half, y1 + pad),
                rg.Interval(z0 - pad, z1 + pad),
            ).ToBrep()

        res_a = rg.Brep.CreateBooleanIntersection([brep], [box_a], bool_tol)
        res_b = rg.Brep.CreateBooleanIntersection([brep], [box_b], bool_tol)

        if not res_a or not res_b:
            a = brep
            part_a = brep
            info = "Split boolean failed; returned original Brep."
        else:
            pa = finalize_brep(res_a[0], bool_tol, join_tol)
            pb = finalize_brep(res_b[0], bool_tol, join_tol)

            socket_h = 4.65
            z_socket_floor = z1 - socket_h
            avail_floor = z_socket_floor - z0
            is_solid_dt = avail_floor >= 1.40

            dt_label = "None (Straight Split)"
            if enable_dovetail:
                if is_solid_dt:
                    dt_depth = 3.20
                    dt_neck = 7.60
                    dt_head = 11.60
                    zm0 = z0 + 0.02
                    zm1 = z_socket_floor - 0.10
                    zf0 = z0 - 0.50
                    zf1 = z_socket_floor + 0.50
                    dt_label = "Solid Dovetail ({:.1f}mm deep)".format(dt_depth)
                else:
                    dt_depth = 1.20
                    dt_neck = 5.20
                    dt_head = 7.20
                    zm0 = z0 + 0.02
                    zm1 = z0 + 2.00
                    zf0 = z0 - 0.50
                    zf1 = z0 + 2.20
                    dt_label = "Hollow Wall Dovetail ({:.1f}mm deep)".format(dt_depth)

                males = []
                females = []
                c_face_a = c_split - seam_half
                c_face_b = c_split + seam_half
                c_emb = c_face_a - 0.30
                c_tip = c_face_b + dt_depth
                c_open = c_face_b - 0.50
                c_tip_cut = c_tip + joint_tol

                for k in range(n_other):
                    cc = (y0 if split_axis == 0 else x0) + (k + 0.5) * pitch
                    if split_axis == 0:
                        m_pts = [
                            (c_emb, cc - 0.5 * dt_neck),
                            (c_face_b, cc - 0.5 * dt_neck),
                            (c_tip, cc - 0.5 * dt_head),
                            (c_tip, cc + 0.5 * dt_head),
                            (c_face_b, cc + 0.5 * dt_neck),
                            (c_emb, cc + 0.5 * dt_neck),
                        ]
                        f_pts = [
                            (c_open, cc - (0.5 * dt_neck + joint_tol)),
                            (c_face_b, cc - (0.5 * dt_neck + joint_tol)),
                            (c_tip_cut, cc - (0.5 * dt_head + joint_tol)),
                            (c_tip_cut, cc + (0.5 * dt_head + joint_tol)),
                            (c_face_b, cc + (0.5 * dt_neck + joint_tol)),
                            (c_open, cc + (0.5 * dt_neck + joint_tol)),
                        ]
                    else:
                        m_pts = [
                            (cc - 0.5 * dt_neck, c_emb),
                            (cc - 0.5 * dt_neck, c_face_b),
                            (cc - 0.5 * dt_head, c_tip),
                            (cc + 0.5 * dt_head, c_tip),
                            (cc + 0.5 * dt_neck, c_face_b),
                            (cc + 0.5 * dt_neck, c_emb),
                        ]
                        f_pts = [
                            (cc - (0.5 * dt_neck + joint_tol), c_open),
                            (cc - (0.5 * dt_neck + joint_tol), c_face_b),
                            (cc - (0.5 * dt_head + joint_tol), c_tip_cut),
                            (cc + (0.5 * dt_head + joint_tol), c_tip_cut),
                            (cc + (0.5 * dt_neck + joint_tol), c_face_b),
                            (cc + (0.5 * dt_neck + joint_tol), c_open),
                        ]

                    ms = make_dovetail_solid(m_pts, zm0, zm1, join_tol, tol)
                    fs = make_dovetail_solid(f_pts, zf0, zf1, join_tol, tol)
                    if ms is not None:
                        males.append(ms)
                    if fs is not None:
                        females.append(fs)

                if males:
                    unioned = rg.Brep.CreateBooleanUnion([pa] + males, bool_tol)
                    if unioned and len(unioned) == 1:
                        pa = finalize_brep(unioned[0], bool_tol, join_tol)
                    else:
                        for ms in males:
                            step = rg.Brep.CreateBooleanUnion([pa, ms], bool_tol)
                            if step and len(step) == 1:
                                pa = finalize_brep(step[0], bool_tol, join_tol)

                if females:
                    diffed = rg.Brep.CreateBooleanDifference([pb], females, bool_tol)
                    if diffed and len(diffed) == 1:
                        pb = finalize_brep(diffed[0], bool_tol, join_tol)
                    else:
                        for fs in females:
                            step = rg.Brep.CreateBooleanDifference([pb], [fs], bool_tol)
                            if step and len(step) == 1:
                                pb = finalize_brep(step[0], bool_tol, join_tol)

            if pb is not None and preview_gap > 1e-4:
                vec = rg.Vector3d(preview_gap, 0.0, 0.0) if split_axis == 0 else rg.Vector3d(0.0, preview_gap, 0.0)
                pb_moved = pb.DuplicateBrep()
                pb_moved.Translate(vec)
                pb = pb_moved

            part_a = pa
            part_b = pb
            a = [pa, pb]
            axis_label = "X" if split_axis == 0 else "Y"
            all_solid = bool(pa and pa.IsSolid and pb and pb.IsSolid)
            info = (
                "Split {}: {} + {} (of {}x{}) | Seam Relief: {:.2f} mm ({:.2f}/side) | "
                "Joint: {} (tol={:.2f}) | AllSolid: {}"
            ).format(
                axis_label,
                split_idx,
                n_axis - split_idx,
                nx,
                ny,
                2.0 * seam_half,
                seam_half,
                dt_label,
                joint_tol,
                all_solid,
            )
