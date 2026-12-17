# MAK-02 Gridfinity Modular System (Rhino 9 + Grasshopper Python 3)

一套專為 **Rhino 9 + Grasshopper（Python 3 Script 電池）** 設計的互動式、模組化 Gridfinity 參數化工具包，所有尺寸均遵循 [Gridfinity 官方規格](https://gridfinity.xyz/)，並針對 **Bambu Studio / Bambu Lab A1** 之 STEP 匯出與水密拓撲嚴格優化。

> A modular, watertight Grasshopper (Python 3) toolkit for Gridfinity bins, baseplates, and press-fit / over-cap lids in Rhino 9 — engineered for clean `.step` export and zero-warning slicing in Bambu Studio.

---

## 核心設計特色 / Highlights

- **水密 B-Rep 拓撲（Watertight STEP Export）**：全面禁用易在 STEP 匯出產生開放邊緣的 `FilletCurves`，統一以手動逆時針直線 + 三點圓弧（`make_rect()`）搭配 `LoftType.Straight`、`CreatePlanarBreps` 與 `MergeCoplanarFaces` 建構實體。
- **公差分離（Isolated Foot Clearance）**：`clearance` 僅縮細底部插腳；盒身上半部外框嚴格維持 `42.0 * nx × 42.0 * ny`（`body_c = 0.0`），確保多格並排不產生縫隙或尺寸漂移。
- **模組化旁路開關（Bypass Toggle）**：所有後處理／修改型電池皆內建 `enable` 開關，`False` 時原樣透傳上游 `Brep`；無須重新接線即可自由組合功能。
- **獨立可貼入（Zero External Dependencies）**：每個 `.py` 檔僅使用 Python 標準庫與 RhinoCommon（`Rhino`、`Rhino.Geometry`、`rhinoscriptsyntax`），檔案頂部均清楚標註所有 Grasshopper 輸入／輸出端名稱、型別與預設值。
- **Easy-Fit 實測校準**：磁鐵孔、螺絲沉頭與底盤拼接燕尾榫均已針對 FDM 圓孔／外壁收縮特性（Bambu Lab A1 實測）預設 Easy-Fit 公差，並可隨時透過 Slider 微調。

---

## Grasshopper 電池串接架構 / Component Pipeline

```text
[共用參數 Sliders: nx, ny, wall]
   │
   ├──► [bin_body.py V2.2]                  ── 收納盒本體
   │        │
   │        ▼
   │    [bin_magnets.py V1.0]   (enable)    ── 1. 底腳磁鐵孔（每格四角 / 最外四角）
   │        │
   │        ▼
   │    [scoop.py V1.0]         (enable)    ── 2. 內壁底部 1/4 圓弧手指撈位
   │        │
   │        ▼
   │    [label_tab.py V1.0]     (enable)    ── 3. 內壁頂部 45° 無支撐標籤板
   │        │
   │        ▼
   │    [separator.py]          (enable)    ── 4. X / Y 內部分隔板
   │        │
   │        ▼
   │    [stacking_lip.py V1.0]  (enable)    ── 5. 頂部標準 +4.40 mm 堆疊唇邊
   │        │
   │        ▼
   │    [color_rim.py V2.0]     (enable)    ── 6. 1~4 色水平分帶切割（AMS 專用，永遠放最尾）
   │        │
   │        ▼
   │     [Bake / Export .step]
   │
   ├──► [press_fit_lid.py V1.1]             ── 獨立生成：0/1 內嵌壓蓋 或 2 外包冚蓋
   │
   └──► [baseplate.py V1.1] ──► [baseplate_magnets.py V1.1] ──► [baseplate_screws.py V1.1] ──► [baseplate_splitter.py V1.0]
```

---

## 模組清單 / Modules

| 類別 | 檔案 | 版本 | 說明 |
| :--- | :--- | :---: | :--- |
| 本體 | `bin_body.py` | V2.2 | 標準 `42.0 mm` 格距收納盒本體（`z_join = 4.75 mm` 不計入 U 數） |
| 盒底磁鐵 | `bin_magnets.py` | V1.0 | 盒腳向下開孔（`6×2/6×3/5×2/5×3/8×2/8×3` 與自訂，支援最外四角模式） |
| 手指撈位 | `scoop.py` | V1.0 | 內底 1/4 圓弧滑槽，含外圓角防穿出裁切（四邊可選） |
| 標籤板 | `label_tab.py` | V1.0 | 內壁上方標籤平台，自帶 45° 無支撐斜撐（四邊可選） |
| 分隔板 | `separator.py` | V1.0 | X/Y 內部分隔板，含齊頂 `0.02 mm` 防共面布林微差 |
| 堆疊唇邊 | `stacking_lip.py` | V1.0 | 盒頂 `+4.40 mm` 標準堆疊唇邊（45° 無支撐內斜坡、0.50 mm 頂緣） |
| 分色切割 | `color_rim.py` | V2.0 | 1~4 色水平切割（對應 Bambu Lab AMS 4 槽位，含 `p1..p4` 預覽端） |
| 頂蓋 | `press_fit_lid.py` | V1.1 | 支援平頂盒內嵌、唇邊盒內嵌與外包冚蓋（Over-Cap），頂面朝下免支撐 |
| 底盤 | `baseplate.py` | V1.1 | 標準鏤空／加厚實底底盤（含 MUJI 預設格數與 45° 外底倒角限幅保護） |
| 底盤磁鐵 | `baseplate_magnets.py` | V1.1 | 底盤四角磁鐵孔（Easy-Fit `fit_tol=0.50` 預設，可自由調整） |
| 底盤螺絲 | `baseplate_screws.py` | V1.1 | M3/M4 沉頭（帶 `0.40 mm` Sub-flush 防突出）與圓頭沉孔（含中心/四角模式） |
| 底盤拼接 | `baseplate_splitter.py` | V1.0 | 大尺寸底盤沿格線一分為二，含接縫讓位（維持 `42 mm` 跨縫格距）與燕尾榫 |

---

## 使用方式 / Usage

1. 在 Rhino 9 開啟 Grasshopper，於畫布新增 **Python 3 Script** 電池。
2. 貼入對應 `.py` 檔案內容，並依檔案頂部 `Grasshopper Inputs` / `Grasshopper Outputs` 建立相同名稱的輸入與輸出端點（建議將幾何輸入端右鍵設定 `Type Hint → Brep`，實測已內建 `coerce_brep()` 自動相容預設 `ghdoc Object`）。
3. 只開啟最末端輸出電池的 Preview 並 Bake，匯出 `.step` 拖入 Bambu Studio 即可切片。

詳細開發紀錄與實印調校歷程請參閱 [`DEVLOG.md`](DEVLOG.md)。
