# 威秀影城場次規劃 Skill

協助使用者查詢附近的威秀影城，挑選 1〜2 部電影，
並將所有場次排列在同一條時間軸上，方便比較與安排。

## 整體流程

```
1. 了解需求  →  2. 查詢影城  →  3. 查詢場次  →  4. 時間軸比較  →  5. 選場次
```

---

## 安裝需求

首次使用前需要安裝：

```bash
pip install playwright playwright-stealth beautifulsoup4 lxml
playwright install chromium
```

> 威秀影城使用 Akamai WAF 防護，必須透過 Playwright 模擬真實瀏覽器存取。

---

## Step 1：了解需求

若使用者尚未說明，請先詢問：

1. **地區**：在哪個縣市或區域看電影？（例：台北、信義、台中、高雄）
2. **日期**：今天還是指定日期？（預設今天）
3. **電影**：想看哪幾部？（1〜2 部，說電影名稱或關鍵字即可）

---

## Step 2：查詢附近影城

```bash
cd /Users/codingman/git/vscinemas-skill/vscinemas
python3 scraper.py --cinemas --region {地區}
```

例：
```bash
python3 scraper.py --cinemas --region 台北
python3 scraper.py --cinemas --region 台中
python3 scraper.py --cinemas --region 南部
python3 scraper.py --cinemas
```

### 影城輸出格式

```
威秀影城（共 N 家）

  ── 雙北 ──
  [    TP] 台北信義威秀影城
  [    MU] MUVIE CINEMAS 台北松仁
  [    QS] 台北京站威秀影城
  [    BQ] 板橋大遠百威秀影城
  ...
```

**影城代碼**（`--cinema` 參數使用）：

| 代碼 | 影城 | 地區 |
|------|------|------|
| TP | 台北信義威秀 | 雙北 |
| MU | MUVIE CINEMAS 台北松仁 | 雙北 |
| QS | 台北京站威秀 | 雙北 |
| TX | 台北西門威秀 | 雙北 |
| BQ | 板橋大遠百威秀 | 雙北 |
| GM | 中和環球威秀 | 雙北 |
| HU | 新店裕隆城威秀 | 雙北 |
| LK | 林口MITSUI威秀 | 桃竹苗 |
| TY | 桃園統領威秀 | 桃竹苗 |
| TG | 桃園桃知道威秀 | 桃竹苗 |
| HS | 新竹大遠百威秀 | 桃竹苗 |
| BC | 新竹巨城威秀 | 桃竹苗 |
| TZ | 台中大遠百威秀 | 中部 |
| TT01 | MUVIE CINEMAS 台中 | 中部 |
| MM | 台中大魯閣新時代 | 中部 |
| TN | 台南大遠百威秀 | 南部 |
| FC | 台南FOCUS威秀 | 南部 |
| NF | 台南南紡威秀 | 南部 |
| KS | 高雄大遠百威秀 | 南部 |
| HL | 花蓮新天堂樂園 | 東部 |

### 地區關鍵字對照

| 使用者說 | --region 參數 |
|---------|-------------|
| 台北、雙北、北部、新北、板橋… | 台北 |
| 桃園、新竹、頭份 | 桃園 |
| 台中、中部 | 台中 |
| 台南、高雄、南部 | 南部 |
| 花蓮、東部 | 花蓮 |

---

## Step 3：查詢場次清單

確認影城代碼後，先用 `--showtimes` 查看今日上映電影：

```bash
python3 scraper.py --showtimes --cinema {代碼} --date {YYYY-MM-DD}
```

例：
```bash
python3 scraper.py --showtimes --cinema TP --date 2026-03-28
python3 scraper.py --showtimes --cinema TP --movie "超級瑪利歐"
```

### 場次輸出格式

```
台北信義威秀影城  2026-03-28

  超級瑪利歐銀河電影版 (普遍級) [IMAX 3D 英]
    03月28日 星期六  09:00  13:00  17:00  21:00

  超級瑪利歐銀河電影版 (普遍級) [4DX 3D 英]
    03月28日 星期六  11:00  15:00  19:10  23:10

  狸想世界 (普遍級) [4DX 3D 英]
    03月28日 星期六  13:50  21:35
```

根據電影清單，確認使用者要看的電影名稱關鍵字。

---

## Step 4：時間軸比較

最核心功能！將 1〜2 部電影的所有場次視覺化在同一時間軸上：

```bash
python3 scraper.py --timeline --cinema {代碼} --movies "{電影1},{電影2}" --date {日期}
```

例：
```bash
python3 scraper.py --timeline --cinema TP --movies "超級瑪利歐,狸想世界" --date 2026-03-28
```

單部電影：
```bash
python3 scraper.py --timeline --cinema TP --movie "超級瑪利歐" --date 2026-03-28
```

加上片長（速度較慢，需多爬一層）：
```bash
python3 scraper.py --timeline --cinema TP --movies "超級瑪利歐,狸想世界" --durations
```

### 時間軸輸出範例

```
──────────────────────────────────────────────────────────────────────────────
  台北信義威秀影城  2026-03-28 場次時間軸
──────────────────────────────────────────────────────────────────────────────
        09:00       11:00       13:00       15:00       17:00       19:00
        ────────────┬───────────┬───────────┬───────────┬───────────┬─────────
  超級瑪 ▓09:00▓▓▓▓▓▓      ▓13:00▓▓▓▓▓▓      ▓17:00▓▓▓▓▓▓      ▓21:00▓▓▓▓
           [IMAX 3D 英]  100分  場次：09:00  13:00  17:00  21:00

  狸想世 ░░░░░░░░░░░░░13:50░░░░░░      ░21:35░░░░░░░░
           [4DX 3D 英]  100分  場次：13:50  21:35

──────────────────────────────────────────────────────────────────────────────
```

### 時間軸閱讀方式

- `▓▓` = 電影一的播映估計時段
- `░░` = 電影二的播映估計時段
- 時段內標記開場時間（如 `09:00`）
- 預設估計片長 100 分鐘；用 `--durations` 取得實際片長

---

## Step 5：協助選擇場次

看完時間軸後，協助使用者選擇：

### 看一部電影
- 哪個時段最方便？
- 想要哪種廳型（IMAX、4DX、一般數位、GC Gold Class）？

### 看兩部電影（連看）
- 找兩部電影時段**不重疊**的組合
- 中間建議預留至少 **20〜30 分鐘**（散場、買食物、移廳）
- 推薦範例：「電影A 09:00（散場約 10:40）→ 電影B 11:00」

### 廳型說明

| 廳型 | 說明 |
|------|------|
| IMAX | 超大螢幕，音效與畫質頂級 |
| 4DX | 動感座椅、風雨特效 |
| A+ | 高規格音效廳 |
| GC（Gold Class） | 豪華躺椅，含餐飲服務 |
| 數位 | 標準廳 |
| 3D 數位 | 3D 標準廳 |

---

## 進階用法

### 多家影城比較

若使用者猶豫去哪家，可對多家分別執行 `--timeline`：

```bash
python3 scraper.py --timeline --cinema TP --movies "超級瑪利歐,狸想世界"
python3 scraper.py --timeline --cinema QS --movies "超級瑪利歐,狸想世界"
```

### 刷新資料

資料快取 2 小時，若需最新場次：

```bash
python3 scraper.py --refresh --timeline --cinema TP --movies "超級瑪利歐,狸想世界"
```

### 取得 JSON 格式（供進一步分析）

```bash
python3 scraper.py --showtimes --cinema TP --json
python3 scraper.py --cinemas --json
```

---

## 錯誤處理

| 情況 | 處理方式 |
|------|---------|
| 模組未安裝 | `pip install playwright playwright-stealth beautifulsoup4 lxml` |
| Chromium 未安裝 | `playwright install chromium` |
| 快取舊資料 | 加 `--refresh` 強制重新抓取 |
| 電影找不到 | 改用更短的關鍵字，或先用 `--showtimes` 查看正確電影名稱 |
| 場次為空 | 可能該日沒有場次，試試明天的日期 |
