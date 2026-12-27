"""
爬 Brandnew Music 官網的 YOUNITE 行事曆（Mangboard 外掛的 admin-ajax.php）
執行：python crawl_brandnew_schedule.py
輸出：data/brandnew_schedule.csv（每一筆行程一列）
快取：data/raw/brandnew/（每個月的原始回傳，重跑不會重抓）
"""

import json
from html import unescape
import os
import re
import time

import pandas as pd
import requests
from lxml import html as lxml_html

PAGE = "http://www.brandnewmusic.co.kr/portfolio-item/younite/"
AJAX = "http://www.brandnewmusic.co.kr/wp-admin/admin-ajax.php"
START, END = "2022-01", "2025-06"
RAW = "data/raw/brandnew"

# 如果自動抓不到安全碼，打開 F12 → Network → admin-ajax.php → Payload，把三個值貼在這裡
MANUAL_NONCE = {"mb_nonce_value": "", "mb_nonce_time": "", "wp_nonce_value": ""}

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "X-Requested-With": "XMLHttpRequest",
    "Referer": PAGE,
}


def get_nonces(session):
    """打開網頁，從原始碼找出三個安全碼"""
    r = session.get(PAGE, headers={"User-Agent": HEADERS["User-Agent"]}, timeout=30)
    r.raise_for_status()
    found = {}
    for key in ["mb_nonce_value", "mb_nonce_time", "wp_nonce_value"]:
        m = (re.search(rf'name=["\']{key}["\'][^>]*value=["\']([^"\']+)', r.text)
             or re.search(rf'value=["\']([^"\']+)["\'][^>]*name=["\']{key}["\']', r.text)
             or re.search(rf'["\']?{key}["\']?\s*[:=]\s*["\']([^"\']+)', r.text))
        found[key] = m.group(1) if m else MANUAL_NONCE[key]
    return found


def fetch_month(session, nonces, ym):
    os.makedirs(RAW, exist_ok=True)
    path = f"{RAW}/{ym}.json"
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    data = {
        "board_name": "YOUNITE", "page_id": "", "order_by": "fn_pid", "order_type": "desc",
        "category1": "", "category2": "", "category3": "", "search_field": "fn_title", "search_text": "",
        "board_action": "load", "calendar_date": ym, "list_type": "calendar", "action": "mb_template",
        **nonces,
    }
    r = session.post(AJAX, data=data, headers=HEADERS, timeout=30)
    r.raise_for_status()
    js = r.json()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(js, f, ensure_ascii=False)
    time.sleep(1)
    return js


def find_html(js):
    """回傳的 JSON 裡找出放行事曆的 HTML（通常在 html 或 data 欄位）"""
    if isinstance(js, dict):
        best = ""
        for v in js.values():
            h = find_html(v)
            if len(h) > len(best):
                best = h
        return best
    if isinstance(js, list):
        return max((find_html(v) for v in js), key=len, default="")
    if isinstance(js, str) and "<t" in js:
        return js
    return ""


def parse_month(ym, html_text):
    rows = []
    if not html_text:
        return rows
    doc = lxml_html.fromstring(f"<div>{html_text}</div>")
    year, month = map(int, ym.split("-"))
    for td in doc.xpath("//td"):
        text = td.text_content()
        m = re.search(r"\d{1,2}", text)
        if not m:
            continue
        day = int(m.group())
        links = td.xpath(".//a")
        items = []
        for a in links:
            t = re.sub(r"\s+", " ", a.text_content()).strip()
            full = (a.get("title") or "").strip()
            if t and not t.isdigit():
                items.append((full if len(full) > len(t) else t, a.get("href", "")))
        if not items:   # 沒有連結的話，用「[分類]」切開文字
            for part in re.findall(r"\[[^\]]+\][^\[]*", text):
                items.append((re.sub(r"\s+", " ", part).strip(), ""))
        for title, href in items:
            cat = re.match(r"\[([^\]]+)\]", title)
            rows.append({"date": f"{year}-{month:02d}-{day:02d}", "category": cat.group(1) if cat else "",
                         "title": title, "link": href})
    return rows


def fetch_detail(session, nonces, vid, ym):
    """打開單一行程的詳細內容（先試 AJAX，不行再直接開網頁）"""
    path = f"{RAW}/view_{vid}.txt"
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return f.read()
    text = ""
    try:
        data = {"board_name": "YOUNITE", "board_action": "view", "vid": vid, "list_type": "calendar",
                "calendar_date": ym, "order_by": "fn_pid", "order_type": "desc", "action": "mb_template", **nonces}
        r = session.post(AJAX, data=data, headers=HEADERS, timeout=30)
        text = find_html(r.json())
    except Exception:
        pass
    if len(text) < 200:
        r = session.get(PAGE, params={"board_name": "YOUNITE", "board_action": "view", "vid": vid},
                        headers={"User-Agent": HEADERS["User-Agent"]}, timeout=30)
        text = r.text
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    time.sleep(0.5)
    return text


def full_title(detail_html, short):
    """在詳細頁裡找「以截斷標題開頭、最長的那一行」"""
    prefix = re.sub(r"^\[[^\]]+\]\s*", "", short).rstrip(". ").strip()
    if not prefix or not detail_html:
        return ""
    # 詳細頁的 <title> 就是完整標題，例如「[기타] YOUNITE 1ST EP 'YOUNI-BIRTH' 팬사인회」
    m = re.search(r"<title>(.*?)</title>", detail_html, re.S | re.I)
    if m:
        t = re.sub(r"\s+", " ", unescape(m.group(1))).strip()
        t = re.sub(r"^\[[^\]]+\]\s*", "", t)
        if t.startswith(prefix):
            return t
    try:
        doc = lxml_html.fromstring(detail_html)
        lines = [re.sub(r"\s+", " ", t).strip() for t in doc.itertext()]
    except Exception:
        lines = []
    cands = [l for l in lines if l.startswith(prefix) and len(l) > len(prefix)]
    return max(cands, key=len) if cands else ""


FANSIGN_KW = ["팬사인", "사인회", "영상통화", "영통", "팬싸", "fansign", "FANSIGN", "VIDEO CALL", "팬미팅", "럭키드로우", "대면"]


def main():
    s = requests.Session()
    nonces = get_nonces(s)
    print("安全碼：", {k: (v[:6] + "…" if v else "（沒抓到）") for k, v in nonces.items()})

    months = pd.period_range(START, END, freq="M").strftime("%Y-%m")
    rows = []
    for ym in months:
        try:
            js = fetch_month(s, nonces, ym)
        except Exception as e:
            print(f"⚠️ {ym} 失敗：{e}")
            continue
        got = parse_month(ym, find_html(js))
        rows += got
        print(f"  {ym}：{len(got)} 筆")

    df = pd.DataFrame(rows).drop_duplicates()
    if df.empty:
        print("\n⚠️ 一筆都沒抓到。請把 data/raw/brandnew/ 裡任一個 .json 的前 30 行貼給我。")
        return

    # 第二步：[기타] 的標題被截斷，點進去抓完整標題
    df["vid"] = df["link"].str.extract(r"vid=(\d+)")
    df["full_title"] = ""
    todo = df[(df["category"] == "기타") & df["vid"].notna()]
    print(f"\n抓 {len(todo)} 筆 [기타] 的完整標題…（約 {len(todo) // 2 // 60 + 1} 分鐘）")
    for n, (i, r) in enumerate(todo.iterrows(), 1):
        try:
            df.at[i, "full_title"] = full_title(fetch_detail(s, nonces, r["vid"], r["date"][:7]), r["title"])
        except Exception as e:
            print(f"  ⚠️ vid={r['vid']} 失敗：{e}")
        if n % 50 == 0:
            print(f"  {n}/{len(todo)}")
    df["is_fansign"] = df["full_title"].fillna("").apply(lambda t: any(k in t for k in FANSIGN_KW))
    df.to_csv("data/brandnew_schedule.csv", index=False, encoding="utf-8-sig")
    print(f"\n✅ 共 {len(df)} 筆，存到 data/brandnew_schedule.csv")
    print("\n分類統計：")
    print(df["category"].value_counts().head(10).to_string())
    got = df[df["full_title"] != ""]
    print(f"\n完整標題抓到 {len(got)} 筆，其中判斷為簽售／影通：{int(df['is_fansign'].sum())} 筆")
    print("\n完整標題範例：")
    print(got["full_title"].drop_duplicates().head(12).to_string())
    if got.empty:
        print("⚠️ 完整標題沒抓到，請把 data/raw/brandnew/ 裡任一個 view_ 開頭的檔案前 40 行貼給我")


if __name__ == "__main__":
    main()