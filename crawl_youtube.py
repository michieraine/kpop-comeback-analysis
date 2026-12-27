"""
YouTube 爬蟲（官方 API）
對每一次回歸：找出發行日前後上傳的官方 MV，抓觀看數、按讚數、留言數，以及熱門留言。

需要：專案資料夾裡的 .env 檔有 YOUTUBE_API_KEY=你的金鑰
執行：python crawl_youtube.py
輸出：data/youtube_mv.csv        每次回歸的 MV 數據（請檢查有沒有抓錯影片）
      data/youtube_comments.csv  熱門留言（不含留言者帳號）
      data/raw/youtube/          API 回傳的原始資料（重跑不會重複花額度）

如果有抓錯的 MV：建立 data/mv_override.csv，欄位 group,album,video_id，
填上正確的影片 ID（網址 watch?v= 後面那串），重跑就會改用你指定的影片。
"""

import hashlib
import json
import os
from datetime import timedelta

import pandas as pd
import requests
from dotenv import load_dotenv

load_dotenv()
API_KEY = os.getenv("YOUTUBE_API_KEY")
API = "https://www.googleapis.com/youtube/v3"
COMEBACKS = "data/comebacks.csv"
OVERRIDE = "data/mv_override.csv"
RAW_DIR = "data/raw/youtube"
MAX_COMMENTS = 300  # 每支 MV 抓幾則熱門留言


def call(endpoint, **params):
    """呼叫 YouTube API（有快取，同樣的請求不會重複花額度）"""
    os.makedirs(RAW_DIR, exist_ok=True)
    key = hashlib.md5(json.dumps([endpoint, params], sort_keys=True).encode()).hexdigest()
    path = f"{RAW_DIR}/{endpoint}_{key}.json"
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    resp = requests.get(f"{API}/{endpoint}", params={**params, "key": API_KEY}, timeout=20)
    data = resp.json()
    if resp.status_code != 200:
        raise RuntimeError(data.get("error", {}).get("message", resp.text))
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    return data


def find_mv(group, release_date):
    """搜尋發行日前後 2 天內上傳、標題有團名和 MV 的影片"""
    after = (release_date - timedelta(days=2)).strftime("%Y-%m-%dT00:00:00Z")
    before = (release_date + timedelta(days=3)).strftime("%Y-%m-%dT00:00:00Z")
    data = call("search", part="snippet", q=f"{group} MV", type="video",
                publishedAfter=after, publishedBefore=before, maxResults=15, order="relevance")
    for item in data.get("items", []):
        title = item["snippet"]["title"]
        t = title.upper().replace("’", "'")
        is_mv = any(k in t for k in ["MV", "M/V", "MUSIC VIDEO"])
        not_extra = not any(k in t for k in ["TEASER", "REACTION", "BEHIND", "MAKING", "SHORTS", "#SHORTS"])
        if group.upper() in t and is_mv and not_extra:
            return item["id"]["videoId"]
    return None


def get_comments(video_id):
    """抓熱門留言，只留內容、按讚數、時間，不記錄留言者"""
    rows, token = [], None
    while len(rows) < MAX_COMMENTS:
        params = dict(part="snippet", videoId=video_id, maxResults=100,
                      order="relevance", textFormat="plainText")
        if token:
            params["pageToken"] = token
        try:
            data = call("commentThreads", **params)
        except RuntimeError as e:
            print(f"    留言抓取失敗（可能關閉留言）：{e}")
            break
        for item in data.get("items", []):
            c = item["snippet"]["topLevelComment"]["snippet"]
            rows.append({
                "video_id": video_id,
                "comment_id": item["id"],
                "text": c["textDisplay"],
                "likes": c.get("likeCount", 0),
                "published_at": c["publishedAt"],
            })
        token = data.get("nextPageToken")
        if not token:
            break
    return rows[:MAX_COMMENTS]


def main():
    if not API_KEY:
        print("⚠️ 找不到 YOUTUBE_API_KEY，請確認 .env 檔的內容和位置")
        return

    comebacks = pd.read_csv(COMEBACKS, parse_dates=["release_date"])
    overrides = {}
    if os.path.exists(OVERRIDE):
        for _, r in pd.read_csv(OVERRIDE).iterrows():
            overrides[(r["group"], r["album"])] = r["video_id"]

    mv_rows, comment_rows = [], []
    for _, cb in comebacks.sort_values(["group", "release_date"]).iterrows():
        group, album, rel = cb["group"], cb["album"], cb["release_date"].date()
        vid = overrides.get((group, album)) or find_mv(group, rel)
        if not vid:
            print(f"⚠️ {group}｜{album}（{rel}）：找不到 MV")
            continue

        info = call("videos", part="snippet,statistics", id=vid)["items"]
        if not info:
            print(f"⚠️ {group}｜{album}：影片 {vid} 不存在")
            continue
        sn, st = info[0]["snippet"], info[0]["statistics"]
        mv_rows.append({
            "group": group,
            "album": album,
            "release_date": rel,
            "video_id": vid,
            "video_title": sn["title"],
            "channel": sn["channelTitle"],
            "published_at": sn["publishedAt"],
            "views": int(st.get("viewCount", 0)),
            "likes": int(st.get("likeCount", 0)),
            "comments": int(st.get("commentCount", 0)),
        })
        comments = get_comments(vid)
        for c in comments:
            c.update(group=group, album=album)
        comment_rows += comments
        print(f"{group}｜{album}：{sn['title'][:40]}…（{sn['channelTitle']}）留言 {len(comments)} 則")

    mv = pd.DataFrame(mv_rows)
    mv.to_csv("data/youtube_mv.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(comment_rows).to_csv("data/youtube_comments.csv", index=False, encoding="utf-8-sig")
    print(f"\n✅ MV {len(mv)} 支、留言 {len(comment_rows)} 則，已存到 data/")
    print("👉 請打開 data/youtube_mv.csv，檢查 video_title 是不是每次回歸正確的主打歌 MV")


if __name__ == "__main__":
    main()