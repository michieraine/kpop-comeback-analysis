"""
人工抽查 AI 標註準確率
每團隨機抽留言，一則一則給你看，你判斷 AI 標的「情緒」和「話題」對不對。
  y = 對   n = 錯   s = 看不懂、跳過（會補下一則）   q = 先存檔離開
結果存在 data/manual_check.csv，中途離開下次會接著做。
執行：python manual_check.py
"""

import os
import pandas as pd

TARGET = 30          # 總共要檢查幾則
OUT = "data/manual_check.csv"

df = pd.read_csv("data/comments_labeled.csv")
df = df[df["sentiment"].notna()]
# 三團輪流排，打亂順序（固定種子）
pool = (df.sample(frac=1, random_state=7)
          .assign(_r=lambda d: d.groupby("group").cumcount())
          .sort_values(["_r", "group"]))

done = pd.read_csv(OUT) if os.path.exists(OUT) else pd.DataFrame(columns=["comment_id", "sentiment_ok", "topic_ok"])
seen = set(done["comment_id"].astype(str))
records = done.to_dict("records")


def ask(question):
    while True:
        a = input(question).strip().lower()
        if a in ("y", "n", "s", "q"):
            return a
        print("  請輸入 y / n / s / q")


checked = sum(1 for r in records if r["sentiment_ok"] in ("y", "n"))
for _, row in pool.iterrows():
    if checked >= TARGET:
        break
    if str(row["comment_id"]) in seen:
        continue
    print("\n" + "─" * 60)
    print(f"[{checked + 1}/{TARGET}]  {row['group']}｜{row['album']}")
    print(f"留言：{str(row['text'])[:300]}")
    print(f"AI 標：情緒 = {row['sentiment']}　話題 = {row['topic']}")

    a = ask("情緒標對了嗎？(y/n/s/q) ")
    if a == "q":
        break
    if a == "s":
        continue
    b = ask("話題標對了嗎？(y/n/q) ")
    if b == "q":
        break
    if b == "s":
        continue
    records.append({"comment_id": row["comment_id"], "sentiment_ok": a, "topic_ok": b})
    seen.add(str(row["comment_id"]))
    checked += 1
    pd.DataFrame(records).to_csv(OUT, index=False, encoding="utf-8-sig")

res = pd.DataFrame(records)
res = res[res["sentiment_ok"].isin(["y", "n"])]
if len(res):
    s = (res["sentiment_ok"] == "y").mean() * 100
    t = (res["topic_ok"] == "y").mean() * 100
    print("\n" + "═" * 60)
    print(f"已檢查 {len(res)} 則")
    print(f"情緒準確率：{s:.0f}%")
    print(f"話題準確率：{t:.0f}%")
    if len(res) < TARGET:
        print(f"（還差 {TARGET - len(res)} 則，再跑一次會接著做）")