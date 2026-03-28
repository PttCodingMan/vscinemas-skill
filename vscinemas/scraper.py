#!/usr/bin/env python3
"""
威秀影城場次爬蟲

使用 Playwright 取得真實瀏覽器資料（繞過 Akamai WAF）

Usage:
  python3 scraper.py --cinemas                          # 列出所有影城
  python3 scraper.py --cinemas --region 北部            # 篩選地區
  python3 scraper.py --showtimes --cinema TP            # 信義威秀今日場次
  python3 scraper.py --showtimes --cinema TP --date 2026-04-01
  python3 scraper.py --showtimes --cinema TP --movie "超級瑪利歐"
  python3 scraper.py --timeline --cinema TP --movies "超級瑪利歐,狸想世界"
  python3 scraper.py --timeline --cinema TP --movies "超級瑪利歐,狸想世界" --date 2026-04-01
  python3 scraper.py --refresh                          # 清除快取
"""

import sys
import json
import re
import argparse
import hashlib
from datetime import date, datetime
from pathlib import Path

# ── 快取 ─────────────────────────────────────────────────

CACHE_DIR = Path("/tmp/vscinemas_cache")
CACHE_TTL_HOURS = 2


def cache_key(s: str) -> str:
    return hashlib.md5(s.encode()).hexdigest()


def load_cache(key: str):
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    p = CACHE_DIR / f"{cache_key(key)}.json"
    if not p.exists():
        return None
    age = datetime.now().timestamp() - p.stat().st_mtime
    if age > CACHE_TTL_HOURS * 3600:
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def save_cache(key: str, data):
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    p = CACHE_DIR / f"{cache_key(key)}.json"
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def clear_cache():
    if CACHE_DIR.exists():
        for f in CACHE_DIR.glob("*.json"):
            f.unlink()
    print("快取已清除", file=sys.stderr)


# ── 影城地區靜態對照 ──────────────────────────────────────

# 依 /api/GetLstDicArea 順序分組
CINEMA_REGION = {
    "雙北": ["TP", "MU", "MUC", "NL", "QS", "TX", "BQ", "GM", "HU"],
    "桃竹苗": ["LK", "TY", "TG", "HS", "HSGC", "BC", "TF"],
    "中部": ["TZ", "TT01", "TT02", "MM"],
    "南部": ["TN", "FC", "NF", "NFGC", "KS", "KSGC"],
    "東部": ["HL"],
}

# 關鍵字 → 地區名稱（供 --region 篩選用）
REGION_KEYWORDS = {
    "雙北": "雙北", "台北": "雙北", "北部": "雙北",
    "新北": "雙北", "板橋": "雙北", "中和": "雙北", "新店": "雙北",
    "林口": "桃竹苗", "桃園": "桃竹苗", "新竹": "桃竹苗",
    "頭份": "桃竹苗", "苗栗": "桃竹苗", "桃竹苗": "桃竹苗",
    "台中": "中部", "中部": "中部",
    "台南": "南部", "高雄": "南部", "南部": "南部",
    "花蓮": "東部", "台東": "東部", "東部": "東部",
}


def cinema_region(code: str) -> str:
    # Code may have suffixes like HSGC → base HS
    for region, codes in CINEMA_REGION.items():
        if code in codes:
            return region
    # Try prefix match
    for region, codes in CINEMA_REGION.items():
        if any(code.startswith(c) or c.startswith(code) for c in codes):
            return region
    return "其他"


# ── Playwright 工具 ───────────────────────────────────────

def _get_playwright_page():
    try:
        from playwright.sync_api import sync_playwright
        from playwright_stealth import Stealth
    except ImportError:
        print("請安裝必要套件：\n  pip install playwright playwright-stealth beautifulsoup4 lxml\n  playwright install chromium",
              file=sys.stderr)
        sys.exit(1)

    p = sync_playwright().start()
    # channel="chromium" 使用系統安裝版，可繞過 Akamai 無頭瀏覽器偵測
    browser = p.chromium.launch(headless=True, channel="chromium")
    ctx = browser.new_context(
        user_agent=(
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/122.0.0.0 Safari/537.36"
        ),
        locale="zh-TW",
        viewport={"width": 1280, "height": 720},
    )
    page = ctx.new_page()
    try:
        Stealth().apply_stealth_sync(page)
    except Exception:
        pass  # stealth 失敗時繼續
    return p, browser, page


# ── 取得影城列表 ──────────────────────────────────────────

def get_cinemas(use_cache=True) -> list:
    """
    回傳：
    [{"code": "TP", "id": "1", "name": "台北信義威秀影城", "region": "雙北"}, ...]
    """
    cache_k = "cinemas_v1"
    if use_cache:
        cached = load_cache(cache_k)
        if cached:
            return cached

    p, browser, page = _get_playwright_page()
    try:
        page.goto("https://www.vscinemas.com.tw/ShowTimes/", timeout=30000)
        page.wait_for_timeout(3000)

        raw = page.evaluate("""
            async () => {
                const r = await fetch('/api/GetLstDicCinema');
                return await r.json();
            }
        """)
    finally:
        browser.close()
        p.stop()

    cinemas = []
    for item in raw:
        parts = item.get("strValue", "").split("|", 1)
        cinema_id = parts[0] if parts else ""
        code = parts[1] if len(parts) > 1 else parts[0] if parts else ""
        name = item.get("strText", "")
        cinemas.append({
            "code": code,
            "id": cinema_id,
            "name": name,
            "region": cinema_region(code),
        })

    save_cache(cache_k, cinemas)
    return cinemas


# ── 解析場次 HTML ─────────────────────────────────────────

def _parse_showtimes_html(html: str, target_date: str = None) -> list:
    """
    解析 GetShowTimes 回傳的 HTML，回傳：
    [{"name": "...", "screen_type": "...", "rating": "...", "dates": [{"date": "03月28日 星期六", "times": ["13:40","17:50"]}, ...]}, ...]
    """
    try:
        from bs4 import BeautifulSoup
    except ImportError:
        print("請安裝：pip install beautifulsoup4 lxml", file=sys.stderr)
        sys.exit(1)

    soup = BeautifulSoup(html, "lxml")
    movies = []

    # 電影名稱格式：(screen_type lang)title (rating)
    name_re = re.compile(
        r'^\((?P<screen>[^)]+)\)'   # (3D 數位 英)
        r'\s*(?P<title>.+?)'         # 超級瑪利歐銀河電影版
        r'\s*\((?P<rating>[^)]+)\)'  # (普遍級)
        r'\s*$'
    )

    for movie_div in soup.find_all("div", class_="col-xs-12"):
        # 找 MovieName LangTW
        name_el = None
        for strong in movie_div.find_all("strong", recursive=False):
            classes = strong.get("class", [])
            if "MovieName" in classes and "LangTW" in classes:
                name_el = strong
                break
        if not name_el:
            continue

        full_name = name_el.get_text(strip=True)
        m = name_re.match(full_name)
        if m:
            screen_type = m.group("screen").strip()
            title = m.group("title").strip()
            rating = m.group("rating").strip()
        else:
            screen_type = ""
            title = full_name
            rating = ""

        # 收集日期和場次
        dates_info = []
        current_date = None
        for el in movie_div.descendants:
            if not hasattr(el, "get"):
                continue
            classes = el.get("class", [])
            if "RealShowDate" in classes and "LangTW" in classes:
                current_date = el.get_text(strip=True)
            elif "SessionTimeInfo" in classes:
                times = []
                for t_div in el.find_all("div"):
                    t = t_div.get_text(strip=True)
                    if re.match(r'\d{2}:\d{2}', t):
                        times.append(t[:5])
                if current_date and times:
                    dates_info.append({"date": current_date, "times": times})

        # 若指定日期，只保留該日期
        if target_date and dates_info:
            # target_date 格式 YYYY-MM-DD → 轉成 MM月DD日
            try:
                d = datetime.strptime(target_date, "%Y-%m-%d")
                date_str = f"{d.month:02d}月{d.day:02d}日"
                dates_info = [x for x in dates_info if date_str in x["date"]]
            except Exception:
                pass

        if dates_info:
            movies.append({
                "name": title,
                "screen_type": screen_type,
                "rating": rating,
                "dates": dates_info,
            })

    return movies


# ── 取得場次 ──────────────────────────────────────────────

def get_showtimes(cinema_code: str, target_date: str = None, use_cache=True) -> list:
    """
    取得指定影城的場次清單
    回傳：_parse_showtimes_html 的結果
    """
    cache_k = f"showtimes_{cinema_code}_{target_date or 'all'}"
    if use_cache:
        cached = load_cache(cache_k)
        if cached is not None:
            return cached

    p, browser, page = _get_playwright_page()
    try:
        page.goto("https://www.vscinemas.com.tw/ShowTimes/", timeout=30000)
        page.wait_for_timeout(2000)

        html = page.evaluate(f"""
            async () => {{
                const resp = await fetch('/ShowTimes/ShowTimes/GetShowTimes', {{
                    method: 'POST',
                    headers: {{'Content-Type': 'application/x-www-form-urlencoded'}},
                    body: 'CinemaCode={cinema_code}'
                }});
                return await resp.text();
            }}
        """)
    finally:
        browser.close()
        p.stop()

    movies = _parse_showtimes_html(html, target_date)
    save_cache(cache_k, movies)
    return movies


# ── 取得電影片長 ──────────────────────────────────────────

def get_film_durations(use_cache=True) -> dict:
    """
    爬取 /vsweb/film/index.aspx 並取得每部電影的片長（分鐘）
    回傳：{film_title: duration_mins}
    """
    cache_k = "film_durations_v1"
    if use_cache:
        cached = load_cache(cache_k)
        if cached is not None:
            return cached

    try:
        from bs4 import BeautifulSoup
    except ImportError:
        return {}

    p, browser, page = _get_playwright_page()
    try:
        page.goto("https://www.vscinemas.com.tw/vsweb/film/index.aspx", timeout=30000)
        page.wait_for_timeout(3000)
        content = page.content()

        soup = BeautifulSoup(content, "lxml")
        movie_list = soup.find("ul", class_="movieList")
        film_links = []
        if movie_list:
            for li in movie_list.find_all("li"):
                h2 = li.find("h2")
                title = h2.get_text(strip=True) if h2 else ""
                link_el = li.find("a", href=re.compile(r"detail\.aspx\?id="))
                film_id = ""
                if link_el:
                    m = re.search(r'id=(\d+)', link_el.get("href", ""))
                    if m:
                        film_id = m.group(1)
                if title and film_id:
                    film_links.append((title, film_id))

        # 逐一取得片長
        durations = {}
        for title, film_id in film_links[:30]:  # 最多查 30 部
            try:
                page.goto(f"https://www.vscinemas.com.tw/film/detail.aspx?id={film_id}",
                          timeout=20000)
                page.wait_for_timeout(1000)
                detail = page.content()
                m = re.search(r'片長.*?(\d+)\s*時\s*(\d+)\s*分', detail)
                if m:
                    durations[title] = int(m.group(1)) * 60 + int(m.group(2))
                else:
                    m2 = re.search(r'片長.*?(\d+)\s*分', detail)
                    if m2:
                        durations[title] = int(m2.group(1))
            except Exception:
                pass
    finally:
        browser.close()
        p.stop()

    save_cache(cache_k, durations)
    return durations


# ── 時間軸顯示 ────────────────────────────────────────────

def parse_time_mins(t: str) -> int:
    try:
        h, m = map(int, t.strip().split(":"))
        return h * 60 + m
    except Exception:
        return -1


def build_timeline(cinema_name: str, films_data: list, show_date: str) -> str:
    """
    films_data: [
        {"name": "電影A", "screen_type": "IMAX 3D", "duration": 120,
         "times": ["10:00", "13:30", "17:00"]},
        ...
    ]
    """
    all_mins = []
    for f in films_data:
        for t in f.get("times", []):
            m = parse_time_mins(t)
            if m >= 0:
                all_mins.append(m)
                dur = f.get("duration", 90)
                all_mins.append(m + dur)

    if not all_mins:
        return "（無場次資料）"

    start_h = min(all_mins) // 60
    end_h = (max(all_mins) + 59) // 60 + 1
    if end_h - start_h < 2:
        end_h = start_h + 2
    if end_h - start_h > 20:
        end_h = start_h + 20

    start_min = start_h * 60
    end_min = end_h * 60
    total_mins = end_min - start_min

    WIDTH = 70

    lines = []
    lines.append(f"\n{'─' * 78}")
    lines.append(f"  {cinema_name}  {show_date} 場次時間軸")
    lines.append(f"{'─' * 78}")

    # 時間刻度列
    label_row = " " * 8
    tick_row = " " * 8
    for hr in range(start_h, end_h + 1):
        pos = round((hr * 60 - start_min) / total_mins * WIDTH)
        label = f"{hr:02d}:00"
        pad_l = pos - len(label_row)
        if pad_l >= 0:
            label_row += " " * pad_l + label
        tick_pad = pos - len(tick_row)
        if tick_pad >= 0:
            tick_row += "─" * max(0, tick_pad) + "┬"

    lines.append(label_row)
    lines.append(tick_row + "─" * max(0, WIDTH - len(tick_row) + 8))

    FILLS = ["▓", "░", "▒", "█"]

    for idx, f in enumerate(films_data):
        name = f["name"]
        duration = f.get("duration", 90)
        screen = f.get("screen_type", "")
        fill = FILLS[idx % len(FILLS)]

        row = [" "] * WIDTH
        time_labels = []

        for t_str in sorted(set(f.get("times", []))):
            t = parse_time_mins(t_str)
            if t < start_min or t >= end_min:
                continue
            rel = t - start_min
            pos_s = round(rel / total_mins * WIDTH)
            pos_e = min(round((rel + duration) / total_mins * WIDTH), WIDTH - 1)

            for i in range(pos_s, pos_e + 1):
                if 0 <= i < WIDTH:
                    row[i] = fill

            # 在起始位置印時間
            for ci, ch in enumerate(t_str):
                if 0 <= pos_s + ci < WIDTH:
                    row[pos_s + ci] = ch

            time_labels.append(t_str)

        label = f"{name[:8]:<8}"
        screen_str = f" [{screen}]" if screen else ""
        lines.append(f"  {label} {''.join(row)}")
        dur_str = f"{duration}分" if duration else ""
        lines.append(f"           {screen_str}  {dur_str}  場次：{'  '.join(time_labels) or '（無）'}")
        lines.append("")

    lines.append(f"{'─' * 78}")
    return "\n".join(lines)


# ── 輔助：模糊比對電影名稱 ────────────────────────────────

def match_movies(query: str, movies: list) -> list:
    """從場次清單中找出符合 query 關鍵字的電影（名稱模糊比對）"""
    q = query.strip().lower()
    return [m for m in movies if q in m["name"].lower() or q in m.get("screen_type", "").lower()]


# ── CLI 主程式 ────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="威秀影城場次查詢")
    parser.add_argument("--cinemas", action="store_true", help="列出所有影城")
    parser.add_argument("--region", help="篩選地區（例：台北、北部、台中、南部）")
    parser.add_argument("--cinema", help="影城代碼（例：TP 信義、KS 高雄）")
    parser.add_argument("--showtimes", action="store_true", help="顯示場次清單")
    parser.add_argument("--movie", help="搜尋電影關鍵字")
    parser.add_argument("--movies", help="多部電影關鍵字，逗號分隔（例：超級瑪利歐,狸想世界）")
    parser.add_argument("--timeline", action="store_true", help="顯示時間軸")
    parser.add_argument("--date", help="日期 YYYY-MM-DD（預設今天）")
    parser.add_argument("--durations", action="store_true", help="也取得片長（較慢）")
    parser.add_argument("--refresh", action="store_true", help="清除快取")
    parser.add_argument("--json", dest="as_json", action="store_true", help="輸出 JSON")
    args = parser.parse_args()

    if args.refresh:
        clear_cache()

    use_cache = not args.refresh
    today = date.today().strftime("%Y-%m-%d")
    show_date = args.date or today

    # ── 列出影城 ──
    if args.cinemas or (not args.cinema):
        cinemas = get_cinemas(use_cache=use_cache)

        if args.region:
            target_region = REGION_KEYWORDS.get(args.region, args.region)
            cinemas = [c for c in cinemas
                       if target_region in c["region"]
                       or args.region in c["name"]]

        if args.as_json:
            print(json.dumps(cinemas, ensure_ascii=False, indent=2))
        else:
            print(f"\n威秀影城（共 {len(cinemas)} 家）\n")
            cur_region = ""
            for c in cinemas:
                if c["region"] != cur_region:
                    cur_region = c["region"]
                    print(f"\n  ── {cur_region} ──")
                print(f"  [{c['code']:>6}] {c['name']}")
            print()
        return

    # ── 需要影城代碼的操作 ──
    if not args.cinema:
        print("請指定 --cinema 影城代碼（用 --cinemas 查看代碼）", file=sys.stderr)
        sys.exit(1)

    cinema_code = args.cinema.upper()

    # 取得影城名稱
    cinemas = get_cinemas(use_cache=use_cache)
    cinema_map = {c["code"]: c for c in cinemas}
    cinema_name = cinema_map.get(cinema_code, {}).get("name", f"影城 {cinema_code}")

    # 取得場次
    movies = get_showtimes(cinema_code, target_date=show_date, use_cache=use_cache)

    # ── 場次清單 ──
    if args.showtimes or (not args.timeline):
        if args.movie:
            movies = match_movies(args.movie, movies)

        if args.as_json:
            print(json.dumps(movies, ensure_ascii=False, indent=2))
        else:
            print(f"\n{cinema_name}  {show_date}\n")
            for m in movies:
                st = f"[{m['screen_type']}]" if m.get("screen_type") else ""
                rating = f"({m['rating']})" if m.get("rating") else ""
                print(f"  {m['name']} {rating} {st}")
                for d in m.get("dates", []):
                    print(f"    {d['date']}  {' '.join(d['times'])}")
            if not movies:
                print("  （無場次資料）")
            print()
        return

    # ── 時間軸 ──
    if args.timeline:
        # 確定要看的電影
        queries = []
        if args.movies:
            queries = [q.strip() for q in args.movies.split(",") if q.strip()]
        elif args.movie:
            queries = [args.movie]
        else:
            print("請用 --movies 指定電影，例：--movies \"超級瑪利歐,狸想世界\"", file=sys.stderr)
            sys.exit(1)

        # 取得片長（若需要）
        durations = {}
        if args.durations:
            print("取得片長中...", file=sys.stderr)
            durations = get_film_durations(use_cache=use_cache)

        films_data = []
        for q in queries:
            matched = match_movies(q, movies)
            if not matched:
                print(f"找不到電影：{q}", file=sys.stderr)
                continue

            # 優先選有最多場次的版本
            best = max(matched, key=lambda m: sum(len(d["times"]) for d in m.get("dates", [])))

            # 找今日的場次
            today_times = []
            for d in best.get("dates", []):
                try:
                    dt = datetime.strptime(show_date, "%Y-%m-%d")
                    date_str = f"{dt.month:02d}月{dt.day:02d}日"
                    if date_str in d["date"]:
                        today_times.extend(d["times"])
                except Exception:
                    today_times.extend(d["times"])

            dur = durations.get(best["name"], 100)  # 預設估計 100 分鐘

            films_data.append({
                "name": best["name"],
                "screen_type": best.get("screen_type", ""),
                "duration": dur,
                "times": today_times,
            })

        if not films_data:
            print("無符合的電影場次", file=sys.stderr)
            sys.exit(1)

        if args.as_json:
            print(json.dumps(films_data, ensure_ascii=False, indent=2))
        else:
            print(build_timeline(cinema_name, films_data, show_date))
        return


if __name__ == "__main__":
    main()
