"""
把 data/ 的原始資料整理成「只有統計結果」的公開版，放進 summary/（這個資料夾可以上傳 GitHub）
- 不含粉絲留言原文、留言 ID、影片 ID
- 銷量只保留畫圖需要的彙總數字，並註明來源
執行：python export_summary.py
"""

import os
import shutil

import pandas as pd

os.makedirs("summary", exist_ok=True)

# 1. 小卡專比例：只留發行首週、依專輯和版本加總
cw = pd.read_csv("data/circle_weekly.csv")
cw = cw[(cw["week_offset"] == 0) & cw["weekly_sales"].fillna(0).gt(0)]
(cw.groupby(["group", "album", "release_date", "week_offset", "version"], as_index=False)["weekly_sales"].sum()
   .to_csv("summary/circle_weekly.csv", index=False, encoding="utf-8-sig"))

# 2. 每日銷量：只留畫圖需要的欄位
hd = pd.read_csv("data/hanteo_daily.csv")
hd[["group", "album", "comeback_album", "chart_date", "daily_sales"]].to_csv(
    "summary/hanteo_daily.csv", index=False, encoding="utf-8-sig")

# 3. 留言：只留 AI 標註結果，拿掉留言原文和所有 ID
cl = pd.read_csv("data/comments_labeled.csv")
cl[["group", "album", "language", "region", "sentiment", "topic", "buying"]].to_csv(
    "summary/comments_labeled.csv", index=False, encoding="utf-8-sig")

# 4. 嶄新官網行程：只留簽售那幾筆（公開行程）
bn = pd.read_csv("data/brandnew_schedule.csv")
bn = bn[bn["is_fansign"].astype(str).str.lower() == "true"]
bn[["date", "category", "full_title", "is_fansign"]].to_csv(
    "summary/brandnew_schedule.csv", index=False, encoding="utf-8-sig")

# 5. 簽售行程（人工整理的公開行程）
shutil.copy("data/fansign_events.csv", "summary/fansign_events.csv")

for f in sorted(os.listdir("summary")):
    print(f"✅ summary/{f}（{len(pd.read_csv('summary/' + f))} 列）")
print("\n👉 summary/ 可以上傳 GitHub；data/ 不要上傳")