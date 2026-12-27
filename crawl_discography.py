"""
回歸清單爬蟲（HTML 爬蟲）
從維基百科抓 YOUNITE、ONF、CRAVITY 的專輯表格：
專輯名稱、發行日期、韓國最高排名、韓國累計銷量（Circle Chart）

安裝：pip install lxml
執行：python crawl_discography.py
輸出：data/comebacks.csv
"""

import os
import re
import time
from io import StringIO

import pandas as pd
import requests

GROUPS = {
    "YOUNITE": "https://en.wikipedia.org/wiki/Younite",
    "ONF": "https://en.wikipedia.org/wiki/ONF_discography",
    "CRAVITY": "https://en.wikipedia.org/wiki/Cravity_discography",
}
# 維基百科要求帶 User-Agent，說明是誰在抓
HEADERS = {"User-Agent": "kpop-comeback-analysis/0.1 (university course project)"}
OUTPUT = "data/comebacks.csv"


def flatten(col):
    """表格有兩層標題（例如 Peak chart positions / KOR），合併成一層"""
    if isinstance(col, tuple):
        parts = []
        for c in col:
            c = str(c)
            if c.startswith("Unnamed") or c in parts:
                continue
            parts.append(c)
        return " ".join(parts)
    return str(col)


def clean(text):
    """去掉 [1]、[a] 這類註腳"""
    return re.sub(r"\[[^\]]*\]", "", str(text)).strip()


def find_col(cols, keyword):
    for c in cols:
        if keyword in c.lower():
            return c
    return None


def parse_number(text):
    text = text.replace(",", "")
    m = re.search(r"\d+", text)
    return int(m.group()) if m else None


def crawl_group(group, url):
    html = requests.get(url, headers=HEADERS, timeout=20).text
    tables = pd.read_html(StringIO(html))
    rows = []

    for t in tables:
        # 欄位名稱去掉註腳（例如 KOR[24] → KOR），空白欄位補上編號避免出錯
        t.columns = [clean(flatten(c)) or f"col{i}" for i, c in enumerate(t.columns)]
        cols = list(t.columns)
        details_col = find_col(cols, "details")
        sales_col = find_col(cols, "sales")
        kor_col = next(
            (c for c in cols if re.search(r"\bKOR\b", c) and "sales" not in c.lower()),
            None,
        )

        # 只要「專輯表格」：要有發行資訊、銷量、韓國排名三欄
        if not (details_col and sales_col and kor_col):
            if sales_col:  # 有銷量欄卻沒被認出來，印出欄位方便除錯
                print(f"  （略過一個表格，欄位：{cols}）")
            continue

        for _, r in t.iterrows():
            details = clean(r[details_col])
            m = re.search(r"Released:\s*([A-Z][a-z]+ \d{1,2}, \d{4})", details)
            if not m:
                continue  # 表格最下面的說明列，跳過

            sales_text = clean(r[sales_col])
            kor_sales = re.search(r"KOR:\s*([\d,]+)", sales_text)
            if kor_sales:
                kor_sales = parse_number(kor_sales.group(1))
            elif "JPN" not in sales_text:
                kor_sales = parse_number(sales_text)
            else:
                kor_sales = None

            label = re.search(r"Label:\s*([^;]+?)(?:;|Formats|$)", details)
            rows.append({
                "group": group,
                "album": clean(r[cols[0]]).strip('"'),
                "release_date": pd.to_datetime(m.group(1), format="%B %d, %Y").date(),
                "label": label.group(1).strip() if label else "",
                "kor_peak": parse_number(clean(r[kor_col])),
                "kor_sales_total": kor_sales,
            })

    print(f"{group}: 找到 {len(rows)} 張專輯")
    return rows


def main():
    os.makedirs("data", exist_ok=True)
    all_rows = []
    for group, url in GROUPS.items():
        try:
            all_rows += crawl_group(group, url)
        except Exception as e:
            print(f"⚠️ {group} 抓取失敗：{e}")
        time.sleep(1)  # 禮貌地放慢速度

    df = pd.DataFrame(all_rows)
    if df.empty:
        print("\n⚠️ 一張專輯都沒抓到，把上面印出的訊息截圖給 Claude")
        return
    # 只保留韓國有發行的專輯（日本專輯沒有韓國排名）
    df = df[df["kor_peak"].notna()].sort_values(["group", "release_date"])
    df.to_csv(OUTPUT, index=False, encoding="utf-8-sig")
    print(f"\n✅ 共 {len(df)} 筆，已存到 {OUTPUT}")
    print(df.to_string(index=False))


if __name__ == "__main__":
    main()