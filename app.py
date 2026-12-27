"""
第 4 步：Streamlit 網頁
執行：streamlit run app.py
需要：make_charts.py 在同一個資料夾；.env 裡有 GEMINI_API_KEY（AI 問答用）
"""

import os
import re
import time

import pandas as pd
import requests
import streamlit as st
from dotenv import load_dotenv

import make_charts as mc

load_dotenv()
st.set_page_config(page_title="糊團的回歸策略分析", page_icon="📊", layout="wide")

MODELS = ["gemini-flash-latest", "gemini-flash-lite-latest"]   # 先用聰明的，忙的話退回輕量版
BASE = "https://generativelanguage.googleapis.com/v1beta"


def get_key():
    """本機從 .env 讀；部署到 Streamlit Cloud 時從 Secrets 讀"""
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        try:
            key = st.secrets["GEMINI_API_KEY"]
        except Exception:
            key = None
    return key


@st.cache_data
def load_figures():
    return mc.make_figures()


@st.cache_data
def load_comments():
    try:
        return mc.load_comments()
    except Exception:
        return pd.DataFrame()


# ── 給 AI 讀的資料摘要（RAG 的「知識庫」）──────────────────────────
@st.cache_data
def build_knowledge():
    parts = []
    try:
        cd = mc.load_chodong()
        lines = [f"{r.group}｜{r.album}：{int(r.chodong):,} 張" + ("（約略值）" if str(r.approx).lower() == "yes" else "")
                 for r in cd.itertuples() if pd.notna(r.chodong)]
        parts.append("【歷次回歸初動銷量（Hanteo），依發行順序】\n" + "\n".join(lines))
    except Exception:
        pass
    try:
        cw = pd.read_csv(f"{mc.DATA}/circle_weekly.csv")
        cw = cw[(cw["week_offset"] == 0) & cw["weekly_sales"].fillna(0).gt(0)]
        t = cw.groupby(["group", "album", "version"])["weekly_sales"].sum().unstack(fill_value=0)
        if "小卡專" in t:
            t["share"] = t["小卡專"] / t.sum(axis=1) * 100
            lines = [f"{g}｜{a}：小卡專占 {s:.0f}%" for (g, a), s in t["share"].items()]
            parts.append("【發行首週小卡專（POCA）出貨占比（Circle Chart）】\n" + "\n".join(lines))
    except Exception:
        pass
    parts.append(
        "【每日銷量節奏（Hanteo 每日榜）】\n"
        "CRAVITY Redefine：第 1 天賣出約 50%，之後一路下降（首日集中購買）。\n"
        "ONF UNBROKEN：第 1 天約 37%，第 7～8 天又回升到 10～17%（出現第二波）。\n"
        "YOUNITE INYUN Pt.1：發行當天晚上 6 點才開賣，第 1 天約 2%，第 3 天、第 5 天各有高峰（分好幾波）。\n"
        "推測：中小公司團的後續購買波可能與簽售抽選截止日有關。"
    )
    try:
        ev = pd.read_csv(f"{mc.DATA}/fansign_events.csv")
        ev = ev[~ev["shop"].astype(str).str.contains("範例")]
        if len(ev):
            ev["event_date"] = pd.to_datetime(ev["event_date"])
            first = ev[ev["event_date"] <= "2026-05-20"]
            parts.append(
                f"【簽售活動（人工整理自官方行程）】YOUNITE INYUN Pt.1（2026-05-12 發行）共辦了 {len(ev)} 場簽售，"
                f"{ev['shop'].nunique()} 家唱片行，從 {ev['event_date'].min():%m/%d} 一路辦到 {ev['event_date'].max():%m/%d}，"
                f"其中 1 場在中國（Counting Stars）。發行後第 4 天就開始，第一週有 {len(first)} 場（"
                + "、".join(f"{r.event_date:%m/%d} {r.shop}" for r in first.itertuples())
                + "），與每日銷量第 3～5 天的高峰時間相近。資料只有活動日、沒有抽選截止日；截止日通常在活動前幾天。"
                "ONF、CRAVITY 的簽售日期尚未整理。")
    except Exception:
        pass
    try:
        fc = mc.fansign_counts()
        lines = [f"{r.album}：{r.fansigns} 場" + (f"，初動 {int(r.chodong):,} 張" if pd.notna(r.chodong) else "，初動無資料")
                 for r in fc.itertuples()]
        parts.append("【YOUNITE 每次回歸的國內簽售場數（前 6 張爬自 Brandnew 官網行事曆，INYUN 為人工整理，"
                     "不含日本活動與中國簽售；Youni-T、Y 沒有紀錄）】\n" + "\n".join(lines))
    except Exception:
        pass
    c = load_comments()
    if len(c):
        lines = []
        for col, name in [("region", "地區"), ("topic", "話題"), ("sentiment", "情緒")]:
            t = (c.groupby("group")[col].value_counts(normalize=True).mul(100).round(1)
                 .groupby(level=0).head(4))
            for g in mc.GROUPS:
                if g in t.index.get_level_values(0):
                    s = "、".join(f"{k} {v}%" for k, v in t[g].items())
                    lines.append(f"{g} 留言{name}前幾名：{s}")
        parts.append("【YouTube 留言 AI 分類結果（每支 MV 抽 100 則，人工抽查情緒準確率 100%、話題 97%）】\n" + "\n".join(lines))
    parts.append(
        "【研究重點發現（研究者的分析結論，可直接引用）】\n"
        "1. 換公司後銷量下滑：YOUNITE 在嶄新時期初動一路成長到 Youni-T 的 147,433 張，換到 Para Music 後 INYUN Pt.1 只有 80,644 張（-45%）。"
        "同樣換公司的 ONF（WM→KI）My Self 初動 11.4 萬張、沒有下滑，所以換公司本身不一定會讓銷量掉。\n"
        "2. 簽售撐起銷量：前四張專輯簽售從約 20 場增加到約 45 場，初動也一起成長。"
        "INYUN 辦了約 42 場國內簽售，和 Another（約 43 場、11.1 萬張）差不多，卻少賣約 3 萬張，"
        "平均每場簽售帶動的銷量從約 2,600 張降到約 1,900 張，代表願意為簽售大量購買的核心粉絲變少或購買力下降。\n"
        "3. 簽售形式改變：INYUN 時期從團體面對面簽售，轉為個人簽售與做娃娃、咕卡等體驗活動（研究者觀察）。\n"
        "4. 購買節奏：CRAVITY 第一天賣出約 50% 後一路下降；YOUNITE 和 ONF 有第二波、第三波高峰，"
        "INYUN 發行後第 4 天起幾乎天天有簽售，和銷量波段吻合，顯示中小團銷量很依賴簽售。\n"
        "5. 小卡專：YOUNITE 發行首週小卡專占約 37～67%，CRAVITY 幾乎為 0，小卡專便宜、常被大量購買來衝簽售資格。\n"
        "6. 粉絲：YOUNITE YouTube 留言正面比例最高（約 95%），核心粉絲死忠；留言以英語圈和韓國為主，有在日本辦活動、在中國辦過簽售。"
    )
    parts.append(
        "【背景】YOUNITE 原屬 Brandnew Music，連續 7 次初動成長到 Youni-T 的 14.7 萬張，"
        "換到 Para Music 後的 INYUN Pt.1 初動 8 萬張。ONF 從 WM 換到 KI Entertainment 後，My Self 初動 11.4 萬張，沒有下滑。"
        "CRAVITY 屬大公司 Starship，銷量最高但也有起伏。"
    )
    return "\n\n".join(parts)


def retrieve_comments(question, k=25):
    """簡單檢索：依問題提到的團名、話題關鍵字挑相關留言"""
    c = load_comments()
    if c.empty or "text" not in c.columns:   # 線上版沒有留言原文（隱私），只用統計資料回答
        return []
    d = c.copy()
    groups = [g for g in mc.GROUPS if g.lower() in question.lower()
              or {"YOUNITE": "優耐特", "ONF": "온앤오프", "CRAVITY": "크래비티"}[g] in question]
    if groups:
        d = d[d["group"].isin(groups)]
    topic_kw = {"簽售": "專輯購買與簽售", "專輯": "專輯購買與簽售", "銷量": "專輯購買與簽售", "概念": "歌曲與概念",
                "風格": "歌曲與概念", "歌": "歌曲與概念", "舞台": "舞台與表演", "成員": "成員與顏值", "公司": "公司經營"}
    topics = {v for kw, v in topic_kw.items() if kw in question}
    if topics:
        hit = d[d["topic"].isin(topics)]
        if len(hit) >= 5:
            d = hit
    d = d.sort_values("likes", ascending=False).head(k)
    return [f"[{r.group}｜{r.album}｜{r.sentiment}] {str(r.text)[:200]}" for r in d.itertuples()]


def ask_gemini(question, history):
    key = get_key()
    if not key:
        return "⚠️ 找不到 GEMINI_API_KEY，AI 問答目前無法使用。"
    comments = retrieve_comments(question)
    system = (
        "你是一位 K-pop 產業資料分析師，正在向大學老師介紹一份關於中小型男團回歸策略的研究。"
        "回答原則：\n"
        "1. 只根據下面的資料回答，資料完全沒有的才說「這份研究沒有涵蓋」。\n"
        "2. 先用一兩句直接回答問題，再分點說明，每一點都要引用具體數字（銷量、場數、比例）。\n"
        "3. 問「為什麼」時，要整合多個資料來源（銷量、簽售場數、小卡專、每日銷量節奏、留言）提出可能原因，"
        "並清楚標示哪些是數據、哪些是推測。不要只說「資料沒有解釋原因」。\n"
        "4. 最後只用一句話提醒限制（樣本小、只能說相關），不要長篇。\n"
        "5. 用繁體中文，語氣自然、像在報告，不要自稱「我是分析師」。可以概括留言意思，但不要大段引用留言原文。\n\n"
        + build_knowledge()
        + ("\n\n【與問題相關的粉絲留言（依按讚數排序）】\n" + "\n".join(comments) if comments else "")
    )
    contents = [{"role": m["role"] if m["role"] == "user" else "model", "parts": [{"text": m["content"]}]}
                for m in history[-6:]]
    contents.append({"role": "user", "parts": [{"text": question}]})
    body = {"system_instruction": {"parts": [{"text": system}]}, "contents": contents,
            "generationConfig": {"temperature": 0.3}}
    for model in MODELS:
        for attempt in range(2):
            try:
                r = requests.post(f"{BASE}/models/{model}:generateContent",
                                  headers={"x-goog-api-key": key}, json=body, timeout=90)
            except requests.exceptions.RequestException:
                time.sleep(3)
                continue
            if r.status_code in (429, 500, 502, 503):
                time.sleep(3 * (attempt + 1))
                continue
            if r.status_code != 200:
                break   # 這個型號不能用，換下一個
            try:
                return r.json()["candidates"][0]["content"]["parts"][0]["text"]
            except Exception:
                break
    return "⚠️ Gemini 伺服器目前忙碌，請過一下再問一次。"


# ── 頁面樣式 ─────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+TC:wght@400;500;700;900&family=Silkscreen&family=Gowun+Dodum&display=swap');
html, body, [class*="css"], .stMarkdown, .stChatMessage, button, input, textarea {
  font-family: 'Noto Sans TC', 'PingFang TC', sans-serif !important;
}
.stApp {
  background-color: #eef7ff;
  background-image: radial-gradient(#cfe6ff 1.2px, transparent 1.2px);
  background-size: 22px 22px;
}
[data-testid="stHeader"], [data-testid="stToolbar"], #MainMenu, footer, [data-testid="stDecoration"] { display: none !important; }
.block-container { padding-top: 1.6rem; max-width: 1150px; }

/* Y2K 視窗 */
.win { border: 2px solid #9fd0ff; border-radius: 22px; overflow: hidden; margin-bottom: 24px;
  box-shadow: 0 10px 0 #cfe6ff, 0 14px 34px rgba(58,141,255,.18); background: #fff; }
.win-bar { display: flex; align-items: center; gap: 8px; padding: 10px 16px;
  background: linear-gradient(180deg, #e3f2ff 0%, #b9ddff 100%); border-bottom: 2px solid #9fd0ff;
  font-family: 'Silkscreen', monospace !important; font-size: 13px; color: #2c5fa8; }
.win-bar .dot { width: 12px; height: 12px; border-radius: 50%; border: 1.5px solid #6fa8e6; background: #fff; }
.win-bar .dot:nth-child(1) { background: #ffd1e8; } .win-bar .dot:nth-child(2) { background: #fff3b8; }
.win-bar .dot:nth-child(3) { background: #c9f2df; }
.win-bar .name { margin-left: 8px; }
.hero { position: relative; padding: 40px 48px 38px; overflow: hidden;
  background: linear-gradient(135deg, #bfe5ff 0%, #e4f3ff 45%, #f1e8ff 100%); }
.hero .spark { position: absolute; color: #fff; text-shadow: 0 0 8px #8fcaff; font-size: 26px; }
.hero .tag { display: inline-block; font-family: 'Silkscreen', monospace !important; font-size: 13px; color: #2c5fa8;
  background: rgba(255,255,255,.75); border: 1.5px solid #9fd0ff; padding: 5px 14px; border-radius: 99px; margin-bottom: 14px; }
.hero h1 { font-size: 46px; font-weight: 900; margin: 0 0 6px; line-height: 1.2; padding: 0; color: #1d3a6e;
  text-shadow: 3px 3px 0 #fff, 5px 5px 0 #9fd0ff; letter-spacing: .02em; }
.hero .en { font-family: 'Gowun Dodum', sans-serif !important; font-size: 17px; color: #3a5f99; margin-bottom: 20px; }
.hero .groups span { display: inline-block; margin-right: 8px; padding: 6px 15px; border-radius: 99px;
  font-size: 14px; font-weight: 700; background: #fff; border: 1.5px solid #cfe6ff; box-shadow: 0 3px 0 #cfe6ff; }

/* 泡泡分頁 */
.stTabs [role="tablist"] { gap: 6px; background: rgba(255,255,255,.85); padding: 6px; border-radius: 99px;
  border: 2px solid #cfe6ff !important; width: fit-content; margin-bottom: 8px; }
.stTabs [role="tab"] { height: 42px; padding: 0 22px !important; border-radius: 99px; display: flex; align-items: center; border: none !important; }
.stTabs [role="tab"] p { font-weight: 700 !important; font-size: 15px !important; color: #4a6b9c; }
.stTabs [role="tab"][aria-selected="true"] {
  background: linear-gradient(180deg, #9ad6ff 0%, #4aa3ff 100%) !important;
  box-shadow: inset 0 2px 0 rgba(255,255,255,.7), 0 3px 8px rgba(74,163,255,.35); }
.stTabs [role="tab"][aria-selected="true"] p { color: #fff !important; text-shadow: 0 1px 0 rgba(0,0,0,.12); }
.stTabs .react-aria-SelectionIndicator, .stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] { display: none !important; }

/* 卡片 */
.card { background: #fff; border-radius: 22px; padding: 22px 24px; height: 100%; border: 2px solid #cfe6ff;
  box-shadow: 0 6px 0 #e0efff; position: relative; }
.card::before { content: "✦"; position: absolute; right: 18px; top: 14px; color: #9fd0ff; font-size: 18px; }
.card .label { font-size: 14px; color: #5a7aa8; font-weight: 500; }
.card .value { font-size: 34px; font-weight: 900; color: #1d3a6e; margin: 6px 0 10px; line-height: 1.15; }
.pill { display: inline-block; font-size: 13px; font-weight: 700; padding: 4px 11px; border-radius: 99px; }
.pill.down { background: #ffe3ec; color: #d23a6b; }
.pill.neutral { background: #e3f2ff; color: #2c6fc7; }
.pill.up { background: #e2f7ee; color: #1f8a5a; }
.section-title { font-size: 24px; font-weight: 900; color: #1d3a6e; margin: 28px 0 12px; }
.section-title::before { content: "✧ "; color: #4aa3ff; }
.insight { background: linear-gradient(90deg, #ffffff 0%, #f2f9ff 100%); border: 2px dashed #9fd0ff; border-radius: 18px;
  padding: 18px 22px; margin-top: 18px; color: #1d3a6e; font-size: 16px; line-height: 1.7; }
.q { background: #fff; border-radius: 18px; padding: 15px 20px; border: 2px solid #e0efff; font-size: 16px; margin-bottom: 10px; color: #23406f; }
.q b { color: #2f86e8; }
[data-testid="stPlotlyChart"] { background: #fff; border-radius: 22px; padding: 14px 10px 16px; overflow: visible;
  border: 2px solid #cfe6ff; box-shadow: 0 6px 0 #e0efff; margin-bottom: 20px; }
.stButton button { border-radius: 99px; border: 2px solid #cfe6ff; background: #fff; color: #2f6fc0; font-weight: 700; box-shadow: 0 3px 0 #e0efff; }
.stButton button:hover { background: linear-gradient(180deg, #9ad6ff 0%, #4aa3ff 100%); color: #fff; border-color: #4aa3ff; }
h2, h3 { color: #1d3a6e !important; }
.terms { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }
@media (max-width: 900px) { .terms { grid-template-columns: repeat(2, 1fr); } }
.term { background: #fff; border: 2px solid #cfe6ff; border-radius: 18px; padding: 14px 16px; box-shadow: 0 4px 0 #e0efff; }
.term .w { font-size: 18px; font-weight: 900; color: #1d3a6e; margin-bottom: 2px; }
.term .en { font-family: 'Silkscreen', monospace !important; font-size: 11px; color: #4aa3ff; margin-bottom: 6px; }
.term .d { font-size: 14px; color: #3d5884; line-height: 1.6; }
.why { margin-top: 12px; background: #fff7fb; border: 2px dashed #ffc4dd; border-radius: 16px; padding: 12px 18px; color: #7a3557; font-size: 15px; line-height: 1.7; }
</style>
""", unsafe_allow_html=True)


def card(label, value, note, kind="neutral"):
    return (f"<div class='card'><div class='label'>{label}</div><div class='value'>{value}</div>"
            f"<span class='pill {kind}'>{note}</span></div>")


# ── 頁面 ─────────────────────────────────────────────────────────
st.markdown(f"""
<div class="win">
  <div class="win-bar"><span class="dot"></span><span class="dot"></span><span class="dot"></span>
    <span class="name">comeback_analysis.exe</span></div>
  <div class="hero">
    <span class="spark" style="right:70px;top:26px">✦</span>
    <span class="spark" style="right:150px;top:90px;font-size:16px">✧</span>
    <span class="spark" style="right:40px;top:130px;font-size:18px">✦</span>
    <span class="spark" style="right:230px;top:30px;font-size:14px">✧</span>
    <div class="tag">♡ K-POP DATA STUDY ♡</div>
    <h1>糊團的回歸策略分析</h1>
    <div class="en">What Drives an Emerging K-pop Group's Comeback? A Data Study of YOUNITE</div>
    <div class="groups">
      <span style="color:{mc.COLOR['YOUNITE']}">● YOUNITE</span>
      <span style="color:{mc.COLOR['ONF']}">● ONF</span>
      <span style="color:{mc.COLOR['CRAVITY']}">● CRAVITY</span>
    </div>
  </div>
</div>
""", unsafe_allow_html=True)

figs = load_figures()
tabs = st.tabs(["總覽", "銷量分析", "粉絲分析", "AI 問答", "研究方法與限制"])

with tabs[0]:
    st.markdown("<div class='section-title'>K-pop 科普小站</div>", unsafe_allow_html=True)
    st.markdown("<div class='terms'><div class='term'><div class='w'>🌱 糊團</div><div class='en'>UNDERRATED GROUP</div><div class='d'>還沒大紅、知名度不高的團體（「糊」＝不紅）。本研究指中小型公司出身的男團。</div></div><div class='term'><div class='w'>🎤 回歸</div><div class='en'>COMEBACK</div><div class='d'>發行新專輯、開始一輪新的宣傳期，包含 MV、音樂節目、簽售等活動。</div></div><div class='term'><div class='w'>📈 初動</div><div class='en'>CHODONG</div><div class='d'>專輯發行後第一週的銷量，是韓國粉絲和業界衡量人氣最常用的指標。</div></div><div class='term'><div class='w'>✍️ 簽售</div><div class='en'>FANSIGN</div><div class='d'>買專輯抽資格，抽中就能跟偶像面對面拿簽名、聊天。通常買越多張，中籤機率越高。</div></div><div class='term'><div class='w'>📱 影通</div><div class='en'>VIDEO CALL</div><div class='d'>線上版簽售：抽中後可以跟偶像一對一視訊幾十秒。一樣靠買專輯抽。</div></div><div class='term'><div class='w'>🃏 小卡專</div><div class='en'>POCA ALBUM</div><div class='d'>沒有實體 CD，只有小卡和 QR 碼的便宜版本，常被大量購買來衝簽售資格。</div></div><div class='term'><div class='w'>💿 普通版</div><div class='en'>STANDARD</div><div class='d'>有實體 CD 和寫真書的一般版本。</div></div><div class='term'><div class='w'>📊 Hanteo／Circle</div><div class='en'>SALES CHARTS</div><div class='d'>韓國兩大專輯榜。Hanteo 統計即時銷量；Circle Chart 統計出貨量（扣掉退貨）。</div></div></div>"
                "<div class='why'>💭 <b>為什麼這很重要？</b>中小團的銷量很大一部分來自粉絲為了簽售、影通而<b>一人買很多張</b>，"
                "所以銷量高不一定代表喜歡的人多。這份研究想用資料看出「銷量的真相」。</div>", unsafe_allow_html=True)
    st.markdown("<div class='section-title'>研究問題</div>", unsafe_allow_html=True)
    st.markdown(
        "<div class='q'><b>Q1</b>　什麼因素跟回歸銷量有關？</div>"
        "<div class='q'><b>Q2　銷量的真相</b>：粉絲是真的喜歡才買，還是為了簽售和影通而買？</div>"
        "<div class='q'><b>Q3</b>　粉絲喜歡什麼概念？粉絲在哪裡？</div>"
        "<div class='q'><b>比較對象</b>　YOUNITE（主角）・ONF（中小公司翻紅）・CRAVITY（大公司，但大公司不代表一定會紅）</div>",
        unsafe_allow_html=True)
    st.markdown("<div class='section-title'>三個關鍵發現</div>", unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    c1.markdown(card("YOUNITE 換公司後初動", "80,644 張", "↓ 45%（Youni-T 為 147,433 張）", "down"), unsafe_allow_html=True)
    c2.markdown(card("YOUNITE 小卡專占比", "37～67%", "大公司 CRAVITY 幾乎為 0"), unsafe_allow_html=True)
    c3.markdown(card("YOUNITE 留言正面比例", "95.1%", "三團最高，核心粉絲很死忠", "up"), unsafe_allow_html=True)
    st.markdown("<div class='insight'>💡 中小公司團（YOUNITE、ONF）的每日銷量會出現<b>第二波、第三波</b>，"
                "大公司團 CRAVITY 則是<b>第一天就衝完一半</b>。YOUNITE 這次回歸<b>辦了 44 場簽售、橫跨 3 個月</b>，第一週幾乎天天有簽售，和銷量一波一波的節奏吻合。</div>",
                unsafe_allow_html=True)

with tabs[1]:
    for key in ["chodong", "poca", "fansign_vs_sales", "daily", "fansign"]:
        if key in figs:
            st.plotly_chart(figs[key], width="stretch")
    st.caption("圖例可以點擊來隱藏／顯示某一類；滑鼠移到點上可以看數字。")

with tabs[2]:
    for key in ["region", "topic", "sentiment"]:
        if key in figs:
            st.plotly_chart(figs[key], width="stretch")

with tabs[3]:
    st.subheader("✦ 問 AI 這份研究")
    st.caption("AI 會先從資料庫找出相關的分析數字和粉絲留言，再根據這些內容回答（RAG，檢索增強生成）。")
    if "chat" not in st.session_state:
        st.session_state.chat = []
    examples = ["YOUNITE 換公司後銷量為什麼下滑？", "三團的粉絲主要在哪些地區？", "粉絲買專輯是因為喜歡還是為了簽售？"]
    cols = st.columns(len(examples))
    clicked = None
    for col, q in zip(cols, examples):
        if col.button(q, width="stretch"):
            clicked = q
    for m in st.session_state.chat:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])
    q = st.chat_input("輸入你的問題…") or clicked
    if q:
        with st.chat_message("user"):
            st.markdown(q)
        with st.chat_message("assistant"):
            with st.spinner("AI 正在查資料…"):
                ans = ask_gemini(q, st.session_state.chat)
            st.markdown(ans)
        st.session_state.chat += [{"role": "user", "content": q}, {"role": "assistant", "content": ans}]

with tabs[4]:
    st.subheader("資料來源與方法")
    st.markdown(
        "| 步驟 | 內容 |\n|---|---|\n"
        "| 人工整理 | YOUNITE INYUN 的 44 場簽售行程（官方公布） |\n"
        "| 爬蟲 | Brandnew Music 官網行事曆（WordPress admin-ajax，531 筆行程，點進 295 筆詳細頁辨識出 247 場簽售） |\n"
        "| 爬蟲 | Wikipedia 專輯資料、Circle Chart 週榜 API（出貨量、小卡專分版）、Hanteo News 每日榜文章、YouTube Data API（MV 數據與留言） |\n"
        "| 生成式 AI | Gemini 為 3,400 則留言標註語言、地區、情緒、話題；人工抽查 30 則：情緒 100%、話題 97% |\n"
        "| 視覺化 | Plotly 互動圖表 |\n"
        "| 網頁 | Streamlit，含 RAG 問答 |"
    )
    st.subheader("研究限制")
    st.markdown(
        "- 只有 3 個團，屬於**個案研究**，只能說「相關」，不能說「因果」\n"
        "- Circle Chart 是**出貨量**（扣掉退貨），不是實際賣給粉絲的數量\n"
        "- Hanteo 每日榜只有**前 10 名**，而且 2025 年中以後才有\n"
        "- 簽售相關討論多在 X 和 Berriz，YouTube 留言很少提到（只有 1～2%）\n"
        "- 簽售行程為人工整理，只有活動日、沒有抽選截止日；目前只整理了 YOUNITE INYUN\n"
        "- YouTube 觀看數可能受廣告影響，因此以留言和按讚為主；ONF 早期 MV 與合作曲 Infuse 未納入\n"
        "- 留言每支 MV 隨機抽 100 則"
    )
    st.caption("資料著作權屬於原網站，本專案只公開程式碼與分析結果，不公開原始資料。")