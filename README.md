# 糊團的回歸策略分析：YOUNITE × ONF × CRAVITY

**What Drives an Emerging K-pop Group's Comeback? A Data Study of YOUNITE**

結合**爬蟲、生成式 AI、互動視覺化與網頁**的完整資料專案。研究中小型男團 YOUNITE 的專輯銷量從哪裡來、有多少是靠簽售活動撐起來的，並和 ONF（中小公司翻紅）、CRAVITY（大公司）比較。

🔗 **網站：** https://comeback-analysis.streamlit.app/
🎬 **影片：** _上傳後貼上 YouTube 網址_

---

## 研究問題

1. 什麼因素跟回歸銷量有關？
2. **銷量的真相：** 粉絲是真的喜歡才買，還是為了簽售和影通而買？
3. 粉絲喜歡什麼概念？粉絲在哪裡？

## 主要發現

- **YOUNITE 在嶄新時期初動每次都成長，最高到 Youni-T 的 147,433 張；換公司後的 INYUN Pt.1 掉到 80,644 張（-45%）。**
- **簽售場數和銷量一起成長。** 前四張專輯的國內簽售從約 20 場增加到約 45 場，初動也一路上升。INYUN 和 Another 辦的場數差不多（約 42 vs 43 場），卻少賣了約 3 萬張，代表平均每場簽售帶動的銷量變少。
- **中小公司團分好幾波買，大公司團第一天就衝完。** CRAVITY 第一天就賣出約 50%；YOUNITE 和 ONF 都出現第二波、第三波高峰，和簽售行程的時間吻合。
- **小卡專（POCA）** 占 YOUNITE 發行首週出貨量的約 37～67%，CRAVITY 幾乎為 0。
- 用 Gemini 分類 **3,400 則 YouTube 留言**（人工抽查 30 則：情緒準確率 100%、話題 97%），YOUNITE 的正面留言比例最高（95.1%）。

> 只有 3 個團，屬於個案研究，結果只能說明「相關」，不能說明「因果」。

## 研究流程

| 步驟 | 內容 | 工具 |
|---|---|---|
| 爬蟲 | Wikipedia 專輯資料、Circle Chart 週榜 API（出貨量、小卡專分版）、Hanteo News 每日榜文章、YouTube Data API（MV 數據與留言）、嶄新官網行事曆（WordPress `admin-ajax.php`，531 筆行程，點進 295 筆詳細頁辨識出 247 場簽售） | `requests`、`pandas`、`lxml` |
| 人工整理 | INYUN Pt.1 的 44 場簽售行程（官方公布） | CSV |
| 生成式 AI | 為 3,400 則留言標註語言、地區、情緒、話題、是否提到買專輯；網頁的 RAG 問答 | Gemini API |
| 視覺化 | 8 張互動圖表 | Plotly |
| 網頁 | 5 個分頁，含 K-pop 科普小站與 AI 問答 | Streamlit |

## 檔案說明

```
crawl_discography.py        # Wikipedia 專輯列表
crawl_circle_weekly.py      # Circle Chart 週榜 API（小卡專分版）
crawl_hanteo_daily.py       # Hanteo News 每日榜文章
crawl_youtube.py            # YouTube Data API：MV 與留言
crawl_brandnew_schedule.py  # 嶄新官網行事曆（WordPress AJAX）
ai_label_comments.py        # Gemini 留言分類
manual_check.py             # 人工抽查 AI 準確率
make_charts.py              # Plotly 圖表
export_summary.py           # 產生可公開的統計版資料（summary/）
app.py                      # Streamlit 網頁
summary/                    # 網站上線用的統計版資料
```

## 在自己電腦執行

```bash
pip install -r requirements.txt
echo "GEMINI_API_KEY=你的金鑰" > .env
streamlit run app.py
```

## 資料與倫理

- 原始資料（`data/`）**不公開**。榜單資料著作權屬於 Circle Chart 與 Hanteo，本專案只公開程式碼與統計結果，並註明來源。
- 粉絲留言只用於統計，不公開帳號名稱與留言原文。
- 爬蟲有快取與等待時間，避免對網站造成負擔。

## 研究限制

- Circle Chart 是**出貨量**（扣掉退貨），不是實際賣給粉絲的數量。
- Hanteo 每日榜只有**前 10 名**，而且 2025 年中以後才有。
- Youni-T、Y 的簽售行程因為平台更換而找不到；ONF、CRAVITY 的簽售行程沒有整理。
- 簽售討論多在 X 和 Berriz，這兩個平台沒有爬；YouTube 留言很少提到簽售。
- YouTube 觀看數可能受廣告影響，因此以留言和按讚為主。