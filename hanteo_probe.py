"""
Hanteo 偵察程式：看看週榜頁面裡藏了哪些欄位
執行：python hanteo_probe.py
"""

import json
import re

import requests

URL = "https://www.hanteochart.com/en/charts/album/weekly/2025-W17"
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) kpop-comeback-analysis (university course project)"}

html = requests.get(URL, headers=HEADERS, timeout=20).text
print(f"網頁大小：{len(html):,} 字元")

# Next.js 會把資料用 self.__next_f.push([1,"..."]) 塞進網頁，把它們全部接起來
chunks = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', html, re.DOTALL)
payload = "".join(json.loads(f'"{c}"') for c in chunks)
print(f"找到 {len(chunks)} 段資料，合計 {len(payload):,} 字元\n")

# 排行榜的每一筆資料都是 {"genre":... 開頭
decoder = json.JSONDecoder()
items = []
for m in re.finditer(r'\{"genre":', payload):
    try:
        obj, _ = decoder.raw_decode(payload, m.start())
        items.append(obj)
    except json.JSONDecodeError:
        pass

print(f"找到 {len(items)} 筆排行榜資料")
if items:
    print("\n=== 第 1 筆的所有欄位 ===")
    print(json.dumps(items[0], ensure_ascii=False, indent=2)[:3000])

    target = next((it for it in items if "YOUNI" in json.dumps(it, ensure_ascii=False)), None)
    if target:
        print("\n=== YOUNI-T 那一筆 ===")
        print(json.dumps(target, ensure_ascii=False, indent=2)[:3000])
else:
    # 找不到的話，印出 rank 附近的原始內容方便除錯
    i = payload.find('"rank":3')
    print("\n找不到 {\"genre\": 開頭的資料，rank 附近的內容：")
    print(payload[max(0, i - 1500): i + 1500])
    