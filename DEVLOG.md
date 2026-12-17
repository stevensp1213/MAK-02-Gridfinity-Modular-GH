# MAK-02_Gridfinity模組化收納系統 — 開發日誌

> 本專案於 Rhino 9 + Grasshopper（Python 3 Script 電池）開發，目標為建立水密可穩定匯出 `.step` 並於 Bambu Studio（Bambu Lab A1）零錯誤切片列印的模組化 Gridfinity 參數化工具包。

---

## 既有穩定基準（轉入 Antigravity 前已完成驗證）
- **`bin_body.py` (V2.2)**：收納盒本體。確立 `pitch = 42.0 mm`、`r = 4.0 mm`、`z_join = 4.75 mm` 不計入 U 數，且 `clearance` 僅縮細插腳、盒身上半部維持 `body_c = 0.0`。建立無 `FilletCurves` 之 `make_rect()` + `LoftType.Straight` + `CreatePlanarBreps` 水密建面規範。
- **`separator.py`**：內部分隔板模組，支援 X/Y 多格分割與 `drop_h = 0` 時預留 `0.02 mm` 微差避免共面布林失敗。
- **`color_rim.py` (V1)**：頂部雙色邊切割模組，輸出主體與頂部色邊兩件水密實體供 AMS 單次換色列印。

---

## 2026-12-10
- **開發協作轉移**：今日起正式轉用 **Antigravity** 協助架構規劃、模組開發與除錯。
- **建立專案目錄與基準歸檔**：
  - 建立專案資料夾並保存已驗證的 V2.2 基準程式碼（`bin_body.py`、`separator.py`、`color_rim.py`）。
  - 統一於各模組檔案頂部補上 Grasshopper 輸入端名稱、型別、預設值與輸出端規範。
- **架構調整（底盤與補位邊分離）**：
  - 考量 MUJI 檔案盒官方標示內部尺寸與實測存在差異，決定將 **標準底盤（`baseplate.py`）** 與 **外框補位邊（Spacer，日後獨立模組）** 拆分為兩個獨立電池，先實測與驗證標準底盤配合度，再依實測數值決定補位邊設計。
- **完成模組 1：`baseplate.py` V1.0**：
  - 內斜坡剖面嚴格對齊 `bin_body.py` 的 `foot_levels`（`4.65 mm` 標準高度，頂緣保留 `0.10 mm` 微邊防止零厚度非流形邊）。
  - 支援預設格數切換（Custom / MUJI 10cm `2×7` / 15cm `3×7` / 25cm `5×7`）。
  - 加入底部外圍 45° 倒角（`bottom_chamfer`，鏤空狀態下限幅 `2.50 mm` 以確保底緣厚度）與選配四角磁鐵孔開關（`enable_magnets`，預設 `6.18 × 2.0 mm`）。
  - 下一步：匯出 `.step` 拖入 Bambu Studio 檢查水密並實際列印測試與 V2.2 盒身插接的鬆緊度。
- **長期發展路線備忘**：
  1. 封裝為 Grasshopper Plugin（`.ghuser` User Objects 進階至 `.gha` / Yak 套件），解決市面現有外掛盒腳公差過緊的問題。
  2. 製作網頁版參數化生成器（讓無 Rhino 環境的使用者也能直接生成模型）。
  3. 視規格穩定度評估擴展至 Fusion 360 Plugin。

---

## 2026-12-10（晚間更新：底盤實印回報與模組擴充）
- **2×2 無磁鐵底盤實印成功 & 倒角幾何限制修正**：
  - 確認 2×2 無磁鐵底盤實印成功，與 `bin_body` V2.2 配合正常。
  - 發現鏤空底盤設定 `bottom_chamfer = 2.50–3.00 mm` 時，Bambu Studio 出現「懸空區域」警告，調整為 `2.20 mm` 後正常無警告。
  - **原因分析**：鏤空底盤在 `z = 0..0.70 mm` 區段內外斜坡平行，水平壁厚恆為 `2.85 - ch`。當 `ch = 2.50 mm` 時壁厚僅 `0.35 mm`，低於 0.4 mm 噴嘴標準線寬（`0.42 mm`）導致懸空判定；`ch = 2.20 mm` 時壁厚為 `0.65 mm`，可穩定列印（建議 `<= 2.00 mm` 保雙層牆）。
- **`baseplate.py` V1.1 重構**：
  - 鏤空模式下 `bottom_chamfer` 上限收緊為 `2.20 mm`（實底模式維持 `min(3.50, total_h - 1.0)`）。
  - 將磁鐵開孔移出底盤本體，改以 `solid_base_h` 控制實心底板厚度，讓磁鐵與螺絲改由下游獨立電池負責。
- **新增獨立後處理電池（底盤固定模組）**：
  - **`baseplate_magnets.py` V1.0**：支援 `6×2`（官方標準）、`6×3`、`5×2`、`5×3`、`8×2`、`8×3` 一鍵預設與自訂尺寸，含 `fit_tol`、`depth_tol` 與 `enable` 旁路開關。
  - **`baseplate_screws.py` V1.0**：支援 M3/M4 沉頭（Countersunk）與圓頭沉孔（Counterbore）預設及自訂規格，支援每格中心（可與四角磁鐵共存）、僅四角格中心或每格四角三種孔位模式。
- **新增堆疊與頂蓋模組**：
  - **`stacking_lip.py` V1.0**：後處理電池，依 Gridfinity 規格於盒頂延伸 `+4.40 mm` 堆疊唇邊（內底帶 45° 無支撐斜坡、頂緣厚 `0.50 mm` 相容 0.4 mm 噴嘴），支援 `enable` 旁路開關。
  - **`press_fit_lid.py` V1.0**：獨立壓蓋電池，支援對應平頂盒（`for_lip=False`）與有唇邊盒（`for_lip=True`），可調 `lid_clearance`、蓋板厚、裙邊深及 3 種提手（純平／前緣拇指扣耳／頂部提把），採 `z=0` 頂面朝下建構以確保 100% 無支撐列印。

---

## 2026-12-11 ~ 2026-12-12（GH 輸入端相容性修正 & 多色分割升級）
- **通用 `coerce_brep()` 轉換修復**：
  - 修正 Rhino 9 Grasshopper Python 3 電池預設 `ghdoc Object` Type Hint 傳入 `GH_Brep` 或 `Guid` 時，`isinstance(..., rg.Brep)` 失敗導致未顯示模型的問題，已同步套用至 `baseplate_magnets.py`、`baseplate_screws.py`、`stacking_lip.py` 與 `color_rim.py`，並修正 PEP 8 `W305` 空行規範與加強布林刀具法線檢查。
- **`color_rim.py` V2.0 多色分割升級**：
  - 由單一電池支援 **1 至 4 色**水平分帶（對應 Bambu Lab AMS 4 槽位：`color_count`, `rim_h`, `band2_h`, `band3_h`），透過單次平行 Z 區間交集切割原始 `Brep` 避免串接兩顆電池造成的資料樹巢狀與頂環誤切問題。
  - 保留 `a` 清單輸出並新增選配 `enable` 旁路開關、`info` 輸出與 `p1..p4` 獨立顏色預覽輸出端。

---

## 2026-12-13（FDM 實測圓孔收縮修正：磁鐵 & 螺絲 Easy-Fit V1.1）
- **實印回饋**：
  - Bambu Lab A1 原廠切片參數下，CAD `10.18 mm` 磁鐵孔實印內徑縮至約 `9.6x mm`（縮幅約 `0.50–0.55 mm`）。
  - M3 螺絲實裝後螺絲頭凸出插槽底面約 `1 mm`，會頂到上方收納盒腳。
- **`baseplate_magnets.py` V1.1**：
  - 預設改為 **Easy-Fit**（`fit_tol = 0.50 mm`、`depth_tol = 0.20 mm`），並改用 `locals().get(...)` 安全讀取輸入端。
- **`baseplate_screws.py` V1.1**：
  - 全預設規格改為 Easy-Fit 放大孔徑（M3 `3.6 / 7.0`、M4 `4.6 / 9.0`）。
  - 沉頭（Countersunk）上方增加 `0.40 mm` 垂直沉入段（Sub-flush），抵消斜錐面印製收縮並確保螺絲頭完全低於底面。
  - 圓頭沉孔（Counterbore）加深以對應 DIN 912 內六角杯頭高度（M3 `3.2 mm`、M4 `4.2 mm`）。

---

## 2026-12-13（收納盒擴充模組全套完成 & 外包冚蓋升級）
- **`bin_magnets.py` V1.0**：
  - 收納盒底腳磁鐵孔後處理電池，採 Easy-Fit 預設（`fit_tol=0.50`, `depth_tol=0.20`），支援每格四角或僅單盒最外四角（`layout=0/1`），並檢查深度不超過 `4.80 mm` 以確保內底板安全厚度。
- **`scoop.py` V1.0**：
  - 內壁底部 1/4 圓弧手指撈位電池，以三點圓弧 + 封閉外殼裁切（`safe_outer_clip`）防止圓弧穿出外圓角，支援四邊方向切換。
- **`label_tab.py` V1.0**：
  - 內壁頂部 45° 無支撐斜撐標籤板電池，含 `safe_outer_clip` 外圓角保護與 `drop_h=0` 時 `0.02 mm` 微差保護。
- **`press_fit_lid.py` V1.1**：
  - 新增 `lid_style = 2`（外包套蓋／冚蓋 Over-Cap）模式，裙邊包住盒身外緣不佔盒內空間，並向下相容 `for_lip` 內嵌壓蓋模式；全模式皆維持 `z=0` 頂面朝下無支撐列印。

---

## 2026-12-13（午間更新：實印雙底盤拼接問題 & `baseplate_splitter.py`）
- **實印照片回饋**：
  - 將兩塊獨立 `1×2` 底盤並排並用 `2×1` 收納盒跨縫插入時，因 FDM 外壁膨脹（每側約 `+0.10~0.15 mm`）令跨縫格距大於 `42.00 mm`，且無扣合容易滑動錯位，導致跨縫盒難以壓入。
  - 確認 `baseplate_screws.py` V1.1 實印 M3 沉頭完全沉入不突出，以及 `stacking_lip.py` + `color_rim.py` 實印外觀整潔。
- **新增 `baseplate_splitter.py` V1.0**：
  - 支援將大型底盤（如 7 格 MUJI 底盤）沿格線一分為二（`split_axis`, `split_cell`），自動於接縫每側內縮 `0.12 mm`（`seam_gap=0.24 mm`）吸收外壁膨脹、確保跨縫維持精準 `42.00 mm`。
  - 內建避開 `±13 mm` 四角磁鐵與中心螺絲嘅每格中心燕尾榫（Dovetail，`joint_tol=0.20 mm`），同時支援實底與鏤空底盤。
