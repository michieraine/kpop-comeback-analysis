"""
Hanteo News 每日銷量爬蟲（HTML 爬蟲）
Hanteo News 的機器人記者每天發文報導「每日實體專輯榜」前幾名的銷量。
這支程式翻每次回歸發行後 10 天內的文章，挑出三個團的，記下每天的銷量。

執行：python crawl_hanteo_daily.py
輸出：data/hanteo_daily.csv
快取：data/raw/hanteo/（抓過的文章存起來，重跑不會重抓）
"""

import os
import re
import time
from datetime import date, datetime, timedelta

import pandas as pd
import requests

GROUPS = ["YOUNITE", "ONF", "CRAVITY"]
COMEBACKS = "data/comebacks.csv"
OUTPUT = "data/hanteo_daily.csv"
CACHE_DIR = "data/raw/hanteo"
DAYS_AFTER = 10       # 發行後抓幾天
START_FROM = date(2024, 1, 1)  # 比這更早的回歸先不抓
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) kpop-comeback-analysis (university course project)"}

# 已知的「文章編號 ↔ 發文日期」，用來估計某一天的文章編號大概在哪
ANCHORS = [
    (81011, date(2025, 7, 7)),
    (84252, date(2025, 10, 15)),
    (90741, date(2026, 4, 26)),
    (91285, date(2026, 5, 14)),
    (92516, date(2026, 6, 22)),
]
MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"


def fetch(article_id):
    """抓一篇文章的純文字（有快取）；文章不存在回傳 None"""
    os.makedirs(CACHE_DIR, exist_ok=True)
    path = f"{CACHE_DIR}/{article_id}.txt"
    if os.path.exists(path):
        text = open(path, encoding="utf-8").read()
        return text or None

    try:
        resp = requests.get(f"https://hanteonews.com/en/article/{article_id}", headers=HEADERS, timeout=20)
    except requests.RequestException:
        return None
    time.sleep(0.7)  # 禮貌地放慢速度
    text = ""
    if resp.status_code == 200:
        html = resp.text
        title = re.search(r'<meta property="og:title" content="([^"]*)"', html)
        body = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.S)
        body = re.sub(r"<[^>]+>", " ", body)
        body = re.sub(r"\s+", " ", body)
        text = (title.group(1) if title else "") + "\n" + body
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return text or None


def publish_date(text):
    m = re.search(rf"({MONTHS}) (\d{{1,2}}), (20\d\d)", text)
    return datetime.strptime(" ".join(m.groups()), "%B %d %Y").date() if m else None


def guess_id(d):
    """用已知的編號推估某一天的文章編號（每天大約 31 篇）"""
    pts = sorted(ANCHORS, key=lambda x: x[1])
    lo, hi = pts[0], pts[-1]
    for a, b in zip(pts, pts[1:]):
        if a[1] <= d <= b[1]:
            lo, hi = a, b
            break
    else:
        lo, hi = (pts[0], pts[1]) if d < pts[0][1] else (pts[-2], pts[-1])
    rate = (hi[0] - lo[0]) / max((hi[1] - lo[1]).days, 1)
    return int(lo[0] + rate * (d - lo[1]).days)


def date_near(article_id):
    """從某個編號往後找，回傳第一篇存在的文章的（編號, 日期）"""
    for k in range(article_id, article_id + 15):
        text = fetch(k)
        if text and publish_date(text):
            return k, publish_date(text)
    return None, None


def find_start_id(target):
    """找到發文日期剛好在 target 之前的文章編號"""
    aid = guess_id(target)
    for _ in range(40):
        k, d = date_near(aid)
        if d is None:
            return None
        if d >= target:
            aid -= 31   # 太晚了，往前一天
        elif (target - d).days > 1:
            aid += 31 * ((target - d).days - 1)  # 太早了，往後跳
        else:
            return k
    return None


def parse(text, article_id):
    """解析一篇每日排行文章"""
    m = re.search(rf"\[Daily Ranking: ({MONTHS}) (\d{{1,2}})\w*\] (.+?)['’]s ['‘](.+?)['’] Places (\d+)", text)
    if not m:
        return None
    month, day, artist, album, rank = m.groups()
    pub = publish_date(text)
    year = pub.year if pub else None
    if pub and pub.month == 1 and month == "December":
        year -= 1  # 1 月初發的文章報的是去年 12 月底
    sales = re.search(r"sales of ([\d,]+) copies from", text)
    cumulative = re.search(r"cumulative album sales of ([\d,]+) copies", text)
    chodong = re.search(r"Initial Chodong sales amount of .*? reached ([\d,]+) copies", text)
    num = lambda x: int(x.group(1).replace(",", "")) if x else None
    return {
        "article_id": article_id,
        "chart_date": datetime.strptime(f"{month} {day} {year}", "%B %d %Y").date() if year else None,
        "artist": artist.strip(),
        "album": album.strip(),
        "daily_rank": int(rank),
        "daily_sales": num(sales),
        "cumulative_sales": num(cumulative),
        "chodong_final": num(chodong),
    }


def main():
    comebacks = pd.read_csv(COMEBACKS, parse_dates=["release_date"])
    comebacks = comebacks[comebacks["release_date"].dt.date >= START_FROM]

    records, seen = [], set()
    for _, cb in comebacks.sort_values("release_date").iterrows():
        rel = cb["release_date"].date()
        start = find_start_id(rel)
        if start is None:
            print(f"⚠️ {cb['group']}｜{cb['album']}（{rel}）：找不到那段時間的文章")
            continue

        end_date = rel + timedelta(days=DAYS_AFTER + 1)
        found, misses, aid = 0, 0, start
        while misses < 30:
            text = fetch(aid)
            aid += 1
            if not text:
                misses += 1
                continue
            misses = 0
            d = publish_date(text)
            if d and d > end_date:
                break
            row = parse(text, aid - 1)
            if row and any(g in row["artist"].upper() for g in GROUPS) and row["article_id"] not in seen:
                seen.add(row["article_id"])
                row["group"] = next(g for g in GROUPS if g in row["artist"].upper())
                row["comeback_album"] = cb["album"] if row["group"] == cb["group"] else None
                records.append(row)
                if cb["group"] in row["artist"].upper():
                    found += 1
        print(f"{cb['group']}｜{cb['album']}（{rel}）：找到 {found} 天的銷量")

    df = pd.DataFrame(records)
    df.to_csv(OUTPUT, index=False, encoding="utf-8-sig")
    print(f"\n✅ 共 {len(df)} 筆，已存到 {OUTPUT}")
    if not df.empty:
        print(df[["chart_date", "artist", "album", "daily_rank", "daily_sales", "chodong_final"]].to_string(index=False))


if __name__ == "__main__":
    main()