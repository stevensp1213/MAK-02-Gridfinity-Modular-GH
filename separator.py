"""
Gridfinity Separator Module (Rhino 9 / Grasshopper Python 3 Script Component)
=============================================================================
已驗證版本：在收納盒內腔加入 X / Y 方向分隔板（支援齊頂 micro-offset 防共面破面）。

Grasshopper Inputs:
    bin_brep  (Brep)                : 上游輸入的收納盒 Brep
    div_x     (int,   default=1)    : X 方向分格數（1 = 不分隔）
    div_y     (int,   default=1)    : Y 方向分格數（1 = 不分隔）
    wall      (float, default=1.2)  : 盒身側壁厚度 (mm)
    div_wall  (float, default=1.0)  : 內部分隔板厚度 (mm)
    drop_h    (float, default=0.0)  : 隔板低於盒頂距離 (mm)；0 時自動保留 0.02 mm 微差

Grasshopper Outputs:
    a         (Brep)                : 加入分隔板後的水密實體
"""

import Rhino
import Rhino.Geometry as rg
import rhinoscriptsyntax as rs

div_x = max(1, int(round(div_x))) if div_x is not None else 1
div_y = max(1, int(round(div_y))) if div_y is not None else 1
wall = float(wall) if wall is not None else 1.2
div_wall = max(0.4, float(div_wall)) if div_wall is not None else 1.0
drop_h = max(0.0, float(drop_h)) if drop_h is not None else 0.0

doc = Rhino.RhinoDoc.ActiveDoc
tol = doc.ModelAbsoluteTolerance if doc else 0.001
if tol <= 0:
    tol = 0.001

brep = bin_brep if isinstance(bin_brep, rg.Brep) else rs.coercebrep(bin_brep)

if brep is None or (div_x <= 1 and div_y <= 1):
    a = brep
else:
    bbox = brep.GetBoundingBox(True)
    x0, x1 = bbox.Min.X, bbox.Max.X
    y0, y1 = bbox.Min.Y, bbox.Max.Y
    z0, z1 = bbox.Min.Z, bbox.Max.Z

    ix0 = x0 + wall
    ix1 = x1 - wall
    iy0 = y0 + wall
    iy1 = y1 - wall
    iz_floor = z0 + 5.95

    # 方案 B 若 drop_h = 0，保留 0.02mm 微差避開頂面共面布林失敗（低於 0.2mm 層高，切片完全平齊）
    effective_drop = 0.02 if drop_h < 0.02 else drop_h
    iz_top = z1 - effective_drop

    ribs = []
    emb = 0.1

    if iz_top > iz_floor + 0.5 and ix1 > ix0 + 1.0 and iy1 > iy0 + 1.0:
        z_int = rg.Interval(iz_floor - emb, iz_top)

        if div_x > 1:
            y_int = rg.Interval(iy0 - emb, iy1 + emb)
            for k in range(1, div_x):
                cx = ix0 + (ix1 - ix0) * (float(k) / float(div_x))
                x_int = rg.Interval(cx - 0.5 * div_wall, cx + 0.5 * div_wall)
                box = rg.Box(rg.Plane.WorldXY, x_int, y_int, z_int)
                ribs.append(box.ToBrep())

        if div_y > 1:
            x_int = rg.Interval(ix0 - emb, ix1 + emb)
            for m in range(1, div_y):
                cy = iy0 + (iy1 - iy0) * (float(m) / float(div_y))
                y_int = rg.Interval(cy - 0.5 * div_wall, cy + 0.5 * div_wall)
                box = rg.Box(rg.Plane.WorldXY, x_int, y_int, z_int)
                ribs.append(box.ToBrep())

    if not ribs:
        a = brep
    else:
        unioned = rg.Brep.CreateBooleanUnion([brep] + ribs, tol)
        if unioned and len(unioned) == 1:
            out_brep = unioned[0]
        else:
            curr = brep
            for r_brep in ribs:
                step = rg.Brep.CreateBooleanUnion([curr, r_brep], tol)
                if step:
                    curr = step[0]
            out_brep = curr

        out_brep.MergeCoplanarFaces(tol)
        if out_brep.SolidOrientation == rg.BrepSolidOrientation.Inward:
            out_brep.Flip()
        a = out_brep
