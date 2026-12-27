"""
X（推特）測試爬蟲
- 用小帳號登入（第一次執行時你自己在跳出來的瀏覽器裡手動登入）
- 搜尋關鍵字，攔截 X 背後回傳的 JSON（SearchTimeline），整理成 CSV
- 帳號名稱會轉成雜湊碼（匿名化），避免作業裡出現別人的帳號

安裝：
    pip install playwright pandas
    playwright install chromium
執行：
    python x_test_crawler.py
"""

import hashlib
import json
import random
import time
from urllib.parse import quote

import pandas as pd
from playwright.sync_api import sync_playwright

KEYWORDS = [
    "YOUNITE OR 유나이트",
    "ONF OR 온앤오프",
    "CRAVITY OR 크래비티",
]  
SCROLL_TIMES = 8          
WAIT_RANGE = (3, 6)       
OUTPUT = "x_posts.csv"
PROFILE_DIR = "x_profile"  


collected = {} 


def anonymize(name: str) -> str:
    """把帳號名稱轉成短雜湊碼"""
    return hashlib.sha256(name.encode()).hexdigest()[:10] if name else ""


def find_tweets(node, keyword):
    """在 JSON 裡遞迴找出所有推文"""
    if isinstance(node, dict):
        legacy = node.get("legacy")
        if isinstance(legacy, dict) and "full_text" in legacy and "id_str" in legacy:
            user = node.get("core", {}).get("user_results", {}).get("result", {})
            screen_name = (
                user.get("core", {}).get("screen_name")
                or user.get("legacy", {}).get("screen_name", "")
            )
            note = node.get("note_tweet", {}).get("note_tweet_results", {}).get("result", {})
            text = note.get("text") or legacy["full_text"] 
            collected[legacy["id_str"]] = {
                "keyword": keyword,
                "tweet_id": legacy["id_str"],
                "created_at": legacy.get("created_at"),
                "lang": legacy.get("lang"),
                "text": text,
                "likes": legacy.get("favorite_count"),
                "retweets": legacy.get("retweet_count"),
                "replies": legacy.get("reply_count"),
                "views": node.get("views", {}).get("count"),
                "user_hash": anonymize(screen_name),
            }
        for v in node.values():
            find_tweets(v, keyword)
    elif isinstance(node, list):
        for item in node:
            find_tweets(item, keyword)


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch_persistent_context(PROFILE_DIR, headless=False)
        page = browser.pages[0] if browser.pages else browser.new_page()

        page.goto("https://x.com/home")
        input("👉 如果還沒登入，請在瀏覽器裡登入小帳號，登入好之後回來這裡按 Enter...")

        for kw in KEYWORDS:
            current_kw = kw

            def on_response(resp, kw=current_kw):
                if "SearchTimeline" in resp.url:
                    try:
                        find_tweets(resp.json(), kw)
                    except Exception:
                        pass

            page.on("response", on_response)
            before = len(collected)
            page.goto(f"https://x.com/search?q={quote(kw)}&src=typed_query&f=live")
            time.sleep(random.uniform(*WAIT_RANGE))

            for _ in range(SCROLL_TIMES):
                page.mouse.wheel(0, 3000)
                time.sleep(random.uniform(*WAIT_RANGE))

            page.remove_listener("response", on_response)
            print(f"「{kw}」抓到 {len(collected) - before} 篇")

        browser.close()

    df = pd.DataFrame(collected.values())
    df.to_csv(OUTPUT, index=False, encoding="utf-8-sig")
    print(f"\n✅ 總共 {len(df)} 篇，已存到 {OUTPUT}")
    if not df.empty:
        print(df[["keyword", "created_at", "lang", "likes", "text"]].head(10))


if __name__ == "__main__":
    main()