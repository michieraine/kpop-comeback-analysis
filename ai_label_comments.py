"""
AI 留言分類（生成式 AI：Gemini）
把 YouTube 留言一批批交給 Gemini，標上語言、推測地區、情緒、話題、是否提到買專輯/簽售。

需要：.env 檔有 GEMINI_API_KEY=你的金鑰
執行：python ai_label_comments.py
輸出：data/comments_labeled.csv
快取：data/raw/gemini/（每一批的結果都存起來，中斷後重跑會接著做，不會重複花額度）
"""

import hashlib
import json
import os
import time

import pandas as pd
import requests
from dotenv import load_dotenv

load_dotenv()
API_KEY = os.getenv("GEMINI_API_KEY")
MODEL = "gemini-flash-lite-latest"   # 輕量版，比較快、比較不塞
SAMPLE_PER_MV = 100   # 每支 MV 隨機抽幾則留言（固定亂數種子，每次抽到的一樣）
BASE = "https://generativelanguage.googleapis.com/v1beta"
HEADERS = {"x-goog-api-key": API_KEY or ""}   # 金鑰放在 header，不放網址，出錯時才不會印出來
BATCH = 40                   # 一次送幾則留言
WAIT = 5                     # 每次請求之間等幾秒（免費額度有每分鐘次數限制）
CACHE_DIR = "data/raw/gemini"

# 不納入分析的 MV（ONF 早期重新上傳版、合作曲）
EXCLUDE = {
    ("ONF", "You Complete Me"), ("ONF", "We Must Love"), ("ONF", "Go Live"),
    ("ONF", "Spin Off"), ("ONF", "Infuse"),
}

TOPICS = ["歌曲與概念", "舞台與表演", "成員與顏值", "想念與支持", "專輯購買與簽售", "公司經營", "其他"]

PROMPT = """你是 K-pop 粉絲留言的分析助理。以下是 YouTube MV 底下的留言（JSON 陣列，每則有 id 和 text）。
請為每一則留言回傳一個物件，欄位如下：
- id：原本的 id
- language：留言語言的 ISO 639-1 代碼（例如 ko、en、zh、ja、es、pt、id、th、vi），看不出來填 "unknown"
- region：根據語言和內容推測的地區（例如 韓國、台灣、中國、日本、美國/英語圈、巴西、東南亞、拉丁美洲），推測不出來填 "unknown"
- sentiment："positive"、"neutral" 或 "negative"
- topic：從這些選一個最符合的：{topics}
- buying：留言有沒有提到買專輯、衝銷量、簽售、影通、小卡、拆專（true 或 false）

只回傳 JSON 陣列，不要其他文字。

留言：
{comments}"""


def pick_model():
    """從帳號可用的型號裡，找一個真的能回應的 flash 型號（新版優先）"""
    r = requests.get(f"{BASE}/models", headers=HEADERS, timeout=20)
    r.raise_for_status()
    names = [m["name"].split("/")[-1] for m in r.json().get("models", [])
             if "generateContent" in m.get("supportedGenerationMethods", [])]
    skip = ("image", "tts", "live", "audio", "exp", "thinking")
    cands = sorted([n for n in names if "flash" in n and not any(k in n for k in skip)], reverse=True)
    if MODEL in names:
        print(f"✅ 使用型號：{MODEL}")
        return MODEL   # 預設型號在清單裡就直接用；忙碌（503）時 label_batch 會自己等待重試
    for name in cands:
        try:
            t = requests.post(f"{BASE}/models/{name}:generateContent", headers=HEADERS, timeout=60,
                              json={"contents": [{"parts": [{"text": "hi"}]}]})
        except requests.exceptions.RequestException:
            print(f"   {name} 逾時，換下一個")
            continue
        if t.status_code == 200:
            print(f"✅ 使用型號：{name}")
            return name
        print(f"   {name} 不能用（{t.status_code}），換下一個")
    raise RuntimeError(f"找不到可用的 flash 型號，帳號可用的有：{names}")


def label_batch(model, batch):
    """送一批留言給 Gemini（有快取）"""
    os.makedirs(CACHE_DIR, exist_ok=True)
    payload = [{"id": r["comment_id"], "text": str(r["text"])[:500]} for r in batch]
    key = hashlib.md5(json.dumps(payload, ensure_ascii=False).encode()).hexdigest()
    path = f"{CACHE_DIR}/{key}.json"
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)

    prompt = PROMPT.format(topics="、".join(TOPICS), comments=json.dumps(payload, ensure_ascii=False))
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0},
    }
    for attempt in range(6):
        try:
            r = requests.post(f"{BASE}/models/{model}:generateContent",
                              headers=HEADERS, json=body, timeout=180)
        except requests.exceptions.RequestException:
            print("    連線逾時，等 20 秒再試…")
            time.sleep(20)
            continue
        if r.status_code == 429 or r.status_code >= 500:
            wait = 30 * (attempt + 1)
            print(f"    伺服器忙碌（{r.status_code}），等 {wait} 秒再試…")
            time.sleep(wait)
            continue
        r.raise_for_status()
        text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
        result = json.loads(text)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False)
        time.sleep(WAIT)
        return result
    raise RuntimeError("重試多次仍失敗，可能是今天的免費額度用完了，明天再跑會從中斷的地方接著做")


def main():
    if not API_KEY:
        print("⚠️ 找不到 GEMINI_API_KEY，請確認 .env 檔")
        return
    model = pick_model()

    df = pd.read_csv("data/youtube_comments.csv")
    df = df[~df.apply(lambda r: (r["group"], r["album"]) in EXCLUDE, axis=1)]
    df = df[df["text"].astype(str).str.strip() != ""]
    # 抽樣時只拿列號，再用列號取回完整資料（新版 pandas 的 apply 會把 group/album 欄位丟掉）
    idx = (df.groupby(["group", "album"], group_keys=False)[["comment_id"]]
             .apply(lambda g: g.sample(min(len(g), SAMPLE_PER_MV), random_state=42))
             .index)
    df = df.loc[idx].reset_index(drop=True)
    rows = df.to_dict("records")
    print(f"共 {len(rows)} 則留言，分成 {(len(rows) + BATCH - 1) // BATCH} 批處理")

    labels = {}
    fails = 0
    for i in range(0, len(rows), BATCH):
        batch = rows[i:i + BATCH]
        try:
            for item in label_batch(model, batch):
                labels[str(item.get("id"))] = item
            fails = 0
        except Exception as e:
            fails += 1
            print(f"⚠️ 第 {i // BATCH + 1} 批失敗，先跳過：{str(e)[:120]}")
            if fails >= 3:
                print("⚠️ 連續失敗 3 批，可能是今天額度用完了，先停在這裡。明天重跑會接著做。")
                break
            continue
        print(f"  完成 {min(i + BATCH, len(rows))}/{len(rows)}")

    lab = pd.DataFrame(labels.values()).rename(columns={"id": "comment_id"})
    if lab.empty:
        print("⚠️ 沒有任何結果")
        return
    out = df.merge(lab, on="comment_id", how="left")
    out.to_csv("data/comments_labeled.csv", index=False, encoding="utf-8-sig")
    print(f"\n✅ 已標註 {out['sentiment'].notna().sum()} 則，存到 data/comments_labeled.csv")

    done = out[out["sentiment"].notna()]
    print("\n各團正面留言比例：")
    print((done.assign(pos=done["sentiment"].eq("positive"))
           .groupby("group")["pos"].mean().mul(100).round(1).astype(str) + "%").to_string())
    print("\n各團提到買專輯／簽售的留言比例：")
    print((done.groupby("group")["buying"].apply(lambda s: s.astype(str).str.lower().eq("true").mean())
           .mul(100).round(1).astype(str) + "%").to_string())


if __name__ == "__main__":
    main()