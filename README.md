# vscinemas-skill

威秀影城場次規劃 Claude Code Skill。查詢附近影城、瀏覽電影場次，並將多部電影視覺化在同一時間軸上，方便安排觀影計畫。

## 功能

- 依地區列出威秀影城
- 查詢指定影城的當日（或指定日期）場次
- 將 1〜2 部電影的場次顯示在同一時間軸上
- 輔助選擇廳型（IMAX、4DX、GC 等）與連看場次組合

## 安裝

### 1. 安裝 Python 套件

```bash
pip install playwright playwright-stealth beautifulsoup4 lxml
playwright install chromium
```

> 威秀影城使用 Akamai WAF 防護，需透過 Playwright 模擬真實瀏覽器才能存取 API。

### 2. 安裝 Skill

```bash
./install.sh
```

Skill 會安裝至 `~/.claude/skills/vscinemas/`。

## 使用方式

在 Claude Code 中輸入 `/vscinemas`，或直接告訴 Claude 你想看哪部電影、在哪個地區。

Claude 會依序引導你：

1. 確認地區、日期、電影片名
2. 查詢附近影城
3. 查詢場次
4. 顯示時間軸
5. 建議場次組合

## 直接使用 scraper.py

```bash
cd vscinemas/

# 列出所有影城
python3 scraper.py --cinemas

# 篩選地區
python3 scraper.py --cinemas --region 台北

# 查詢場次清單
python3 scraper.py --showtimes --cinema TP --date 2026-03-28

# 搜尋特定電影場次
python3 scraper.py --showtimes --cinema TP --movie "超級瑪利歐"

# 顯示時間軸（兩部電影）
python3 scraper.py --timeline --cinema TP --movies "超級瑪利歐,狸想世界" --date 2026-03-28

# 顯示時間軸（含實際片長，較慢）
python3 scraper.py --timeline --cinema TP --movies "超級瑪利歐,狸想世界" --durations

# 強制重新抓取（忽略快取）
python3 scraper.py --refresh --timeline --cinema TP --movies "超級瑪利歐,狸想世界"

# 輸出 JSON
python3 scraper.py --showtimes --cinema TP --json
```

## 影城代碼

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
| BC | 新竹巨城威秀 | 桃竹苗 |
| TZ | 台中大遠百威秀 | 中部 |
| TT01 | MUVIE CINEMAS 台中 | 中部 |
| MM | 台中大魯閣新時代 | 中部 |
| TN | 台南大遠百威秀 | 南部 |
| KS | 高雄大遠百威秀 | 南部 |
| HL | 花蓮新天堂樂園 | 東部 |

## 時間軸範例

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

- `▓▓` = 電影一的播映估計時段
- `░░` = 電影二的播映估計時段
- 預設估計片長 100 分鐘；加 `--durations` 取得實際片長

## 快取

場次資料快取於 `/tmp/vscinemas_cache/`，TTL 為 2 小時。若需最新資料，加上 `--refresh`。

## 檔案結構

```
vscinemas-skill/
├── vscinemas/
│   ├── SKILL.md      # Claude Code skill 定義
│   └── scraper.py    # 爬蟲主程式
├── install.sh        # 安裝腳本
└── README.md
```

## 授權

[MIT](LICENSE)
