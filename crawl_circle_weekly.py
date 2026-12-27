"""
Circle Chart 每週銷量爬蟲（API 爬蟲）
對 comebacks.csv 裡的每一次回歸，抓「發行當週＋之後 3 週」的專輯週榜，
把普通版和小卡專（POCA）分開記錄。

API：POST https://circlechart.kr/data/api/chart/album
（在 Circle Chart 網頁按 F12 → Network → Fetch/XHR 找到的）

輸出：data/circle_weekly.csv
      data/raw/circle/ 底下存每一週的原始 JSON
"""

import json
import os
import time
from datetime import date, timedelta

import pandas as pd
import requests

API_URL = "https://circlechart.kr/data/api/chart/album"
COMEBACKS = "data/comebacks.csv"
OUTPUT = "data/circle_weekly.csv"
RAW_DIR = "data/raw/circle"
WEEKS_AFTER = 3  # 發行當週之後再抓幾週

# 維基百科專輯表沒有的回歸，手動補上
EXTRA_COMEBACKS = [
    {"group": "YOUNITE", "album": "Y", "release_date": "2024-12-11"},
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) kpop-comeback-analysis (university course project)",
    "Origin": "https://circlechart.kr",
}


def circle_week(d: date):
    """
    把日期換算成 Circle Chart 的（年份, 週次）。
    一週是「週日～週六」，週六落在哪一年就算哪一年，當年第一個週六所在的週是第 1 週。
    驗證：2025-04-20～04-26 = 2025 第 17 週；2026-12-06～12-12 = 2026 第 50 週
    """
    saturday = d + timedelta(days=(5 - d.weekday()) % 7)
    year = saturday.year
    jan1 = date(year, 1, 1)
    first_saturday = jan1 + timedelta(days=(5 - jan1.weekday()) % 7)
    week = (saturday - first_saturday).days // 7 + 1
    return year, week


def fetch_week(year, week):
    """抓某一週的專輯週榜（存過就直接讀檔，不重複請求）"""
    os.makedirs(RAW_DIR, exist_ok=True)
    path = f"{RAW_DIR}/{year}_w{week:02d}.json"
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)

    cur_url = (
        f"circlechart.kr/page_chart/album.circle?nationGbn=T&targetTime={week}"
        f"&hitYear={year}&termGbn=week&yearTime=3"
    )
    data = {
        "nationGbn": "T",
        "termGbn": "week",
        "hitYear": str(year),
        "targetTime": str(week),
        "yearTime": "3",
        "curUrl": cur_url,
    }
    headers = {**HEADERS, "Referer": "https://" + cur_url}
    resp = requests.post(API_URL, data=data, headers=headers, timeout=20)
    resp.raise_for_status()
    result = resp.json()

    with open(path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)
    time.sleep(1)  # 禮貌地放慢速度
    return result


def to_int(x):
    try:
        return int(str(x).replace(",", ""))
    except (TypeError, ValueError):
        return None


def chart_rows(result):
    """API 回傳的 List 可能是 dict 或 list，統一成 list"""
    items = result.get("List", [])
    return list(items.values()) if isinstance(items, dict) else list(items)


def main():
    comebacks = pd.read_csv(COMEBACKS)
    comebacks = pd.concat([comebacks, pd.DataFrame(EXTRA_COMEBACKS)], ignore_index=True)
    comebacks["release_date"] = pd.to_datetime(comebacks["release_date"]).dt.date
    comebacks = comebacks.drop_duplicates(["group", "album"]).sort_values(["group", "release_date"])
    comebacks.to_csv(COMEBACKS, index=False, encoding="utf-8-sig")

    records = []
    for _, cb in comebacks.iterrows():
        group, album, rel = cb["group"], cb["album"], cb["release_date"]
        tracked_ids = set()

        for offset in range(WEEKS_AFTER + 1):
            year, week = circle_week(rel + timedelta(weeks=offset))
            try:
                rows = chart_rows(fetch_week(year, week))
            except Exception as e:
                print(f"⚠️ {year} 第 {week} 週抓取失敗：{e}")
                continue

            artist_rows = [r for r in rows if group.upper() in str(r.get("ARTIST_NAME", "")).upper()]

            # 發行當週和下一週：記下「剛上榜」的專輯（普通版、小卡專各一筆）
            if offset <= 1:
                for r in artist_rows:
                    if r.get("RankStatus") == "new":
                        tracked_ids.add(r.get("seq_aoa"))

            for r in artist_rows:
                if r.get("seq_aoa") not in tracked_ids:
                    continue
                name = str(r.get("ALBUM_NAME", ""))
                is_poca = any(k in name.upper() for k in ["POCA", "PLATFORM", "NEMO", "WEVERSE"])
                records.append({
                    "group": group,
                    "album": album,
                    "release_date": rel,
                    "week_offset": offset,  # 0 = 發行當週
                    "chart_year": year,
                    "chart_week": week,
                    "chart_album_name": name,
                    "version": "小卡專" if is_poca else "普通版",
                    "rank": to_int(r.get("SERVICE_RANKING")),
                    "weekly_sales": to_int(r.get("Album_CNT")),
                    "total_sales": to_int(r.get("Total_CNT")),
                    "distributor": r.get("de_nm"),
                })

        found = len(tracked_ids)
        print(f"{group}｜{album}（{rel}）：追蹤到 {found} 個版本" + ("" if found else " ⚠️ 沒找到"))

    df = pd.DataFrame(records)
    df.to_csv(OUTPUT, index=False, encoding="utf-8-sig")
    print(f"\n✅ 共 {len(df)} 筆，已存到 {OUTPUT}")

    if not df.empty:
        summary = df.pivot_table(
            index=["group", "album", "week_offset"], columns="version",
            values="weekly_sales", aggfunc="sum",
        )
        print(summary.to_string())


if __name__ == "__main__":
    main()