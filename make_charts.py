"""
第 3 步：視覺化圖表（Plotly）
執行：python make_charts.py
輸出：charts/ 資料夾裡每張圖一個 .html，另外 charts/all_charts.html 是全部放在一頁
之後 Streamlit 網頁會直接 import 這個檔案的 make_figures()
"""

import io
import os

import pandas as pd
import plotly.graph_objects as go

# 電腦上有原始資料就用 data/；部署到網路上（沒有 data/）就用公開的統計版 summary/
DATA = "data" if os.path.exists("data/comments_labeled.csv") else "summary"

GROUPS = ["YOUNITE", "ONF", "CRAVITY"]
COLOR = {"YOUNITE": "#257de0", "ONF": "#f47230", "CRAVITY": "#00b894"}
VERSION_COLOR = {"小卡專": "#6a4ce2", "普通版": "#9fb4c8"}
SENT_COLOR = {"positive": "#257de0", "neutral": "#b8b8b8", "negative": "#ec4647"}
SENT_NAME = {"positive": "正面", "neutral": "中立", "negative": "負面"}
FONT = dict(family="PingFang TC, Noto Sans TC, Microsoft JhengHei, sans-serif", size=14, color="#191919")

# 初動銷量（若 data/hanteo_chodong.csv 不存在，就用這份內建資料）
CHODONG_CSV = """group,album,chodong,approx,source
YOUNITE,Youni-Birth,21687,no,https://www.hanteonews.com/en/article/91269
YOUNITE,Youni-Q,43087,no,https://koreansalestwt.blogspot.com/2022/08/younite-sales-summary.html
YOUNITE,Youni-On,63699,no,https://koreansalestwt.blogspot.com/2022/08/younite-sales-summary.html
YOUNITE,빛: Bit Part.1,80182,no,https://markets.financialcontent.com/stocks/article/marketersmedia-2023-6-2-younite-the-refreshing-band-smashes-their-own-record-for-first-week-sales-with-light-bit-part1
YOUNITE,빛: Bit Part.2,,,
YOUNITE,Another,111000,yes,https://grokipedia.com/page/Younite
YOUNITE,Y,,,
YOUNITE,Youni-T,147433,no,https://www.wowkorea.live/topic/read/142144.html
YOUNITE,Inyun Pt. 1,80644,no,crawl_hanteo_daily.py (Hanteo News)
ONF,Spin Off,27680,no,https://koreansalestwt.blogspot.com/2021/05/onf-sales-summary.html
ONF,ONF: My Name,58797,no,https://koreansalestwt.blogspot.com/2021/05/onf-sales-summary.html
ONF,City of ONF,82388,no,https://koreansalestwt.blogspot.com/2021/05/onf-sales-summary.html
ONF,Popping,87117,no,https://koreansalestwt.blogspot.com/2021/05/onf-sales-summary.html
ONF,Storage of ONF,27400,yes,https://karchives.com/onf-first-week-sales/
ONF,Love Effect,102800,yes,https://karchives.com/onf-first-week-sales/
ONF,Beautiful Shadow,,,
ONF,ONF: My Identity,,,
ONF,Unbroken,27562,no,crawl_hanteo_daily.py (Hanteo News)
ONF,ONF: My Self,113916,no,https://www.starnewskorea.com/en/music/2026/06/24/2026062413215898442
CRAVITY,Season 1. Hideout: Remember Who We Are,53160,no,https://koreansalestwt.blogspot.com/2021/01/cravity-sales-summary.html
CRAVITY,Season 2. Hideout: The New Day We Step Into,82254,no,https://www.soompi.com/article/1485983wpp/cravity-sets-personal-record-for-1st-week-album-sales-by-breaking-past-100000-for-first-time
CRAVITY,Season 3. Hideout: Be Our Voice,74020,no,https://koreansalestwt.blogspot.com/2021/01/cravity-sales-summary.html
CRAVITY,The Awakening: Written in the Stars,109123,no,https://www.soompi.com/article/1485983wpp/cravity-sets-personal-record-for-1st-week-album-sales-by-breaking-past-100000-for-first-time
CRAVITY,Liberty: In Our Cosmos,119177,no,https://koreansalestwt.blogspot.com/2021/01/cravity-sales-summary.html
CRAVITY,New Wave,113086,no,https://koreansalestwt.blogspot.com/2021/01/cravity-sales-summary.html
CRAVITY,Master: Piece,192018,no,https://www.soompi.com/article/1614404wpp/cravity-breaks-their-1st-week-sales-record-with-sun-seeker?mobile-app=true&theme=dark/1000
CRAVITY,Sun Seeker,273714,no,https://www.soompi.com/article/1614404wpp/cravity-breaks-their-1st-week-sales-record-with-sun-seeker?mobile-app=true&theme=dark/1000
CRAVITY,Evershine,,,
CRAVITY,Find the Orbit,273000,yes,https://www.allkpop.com/article/2024/12/cravity-wrap-up-first-week-sales-for-find-the-orbit
CRAVITY,Dare to Crave,,,
CRAVITY,Dare to Crave: Epilogue,10327,no,crawl_hanteo_daily.py (Hanteo News)
CRAVITY,Redefine,260769,no,https://www.hanteonews.com/en/article/91038
CRAVITY,Sonorous,177922,no,https://koreansalestwt.blogspot.com/2026/02/top-100-first-dayweek-sales-on-hanteo.html"""


def style(fig, title, subtitle=""):
    t = f"<b>{title}</b>" + (f"<br><span style='font-size:13px;color:#666'>{subtitle}</span>" if subtitle else "")
    fig.update_layout(
        title=dict(text=t, x=0, xanchor="left"), font=FONT, template="plotly_white",
        plot_bgcolor="white", paper_bgcolor="white", margin=dict(l=60, r=30, t=115, b=130),
        legend=dict(orientation="h", yref="container", y=0.01, yanchor="bottom", x=0, traceorder="normal"), hoverlabel=dict(font_size=13),
        bargap=0.35,
    )
    fig.update_xaxes(showgrid=False, linecolor="#ccc")
    fig.update_yaxes(gridcolor="#eee", zeroline=False)
    return fig


def load_chodong():
    path = f"{DATA}/hanteo_chodong.csv"
    df = pd.read_csv(path) if os.path.exists(path) else pd.read_csv(io.StringIO(CHODONG_CSV))
    df["order"] = df.groupby("group").cumcount() + 1   # 檔案裡已照發行順序排好
    return df


def fig_chodong():
    df = load_chodong()
    fig = go.Figure()
    for g in GROUPS:
        d = df[(df["group"] == g) & df["chodong"].notna()]
        approx = d["approx"].astype(str).str.lower().eq("yes").map({True: "（約略值）", False: ""})
        fig.add_trace(go.Scatter(
            x=d["order"], y=d["chodong"], mode="lines+markers", name=g,
            line=dict(color=COLOR[g], width=2), marker=dict(size=9, line=dict(color="white", width=2)),
            customdata=list(zip(d["album"], approx)),
            hovertemplate="<b>" + g + "｜%{customdata[0]}</b><br>初動 %{y:,.0f} 張%{customdata[1]}<extra></extra>",
        ))
        last = d.iloc[-1]
        fig.add_annotation(x=last["order"], y=last["chodong"], text=g, showarrow=False,
                           xanchor="left", xshift=10, font=dict(color="#191919", size=13))
    fig.update_xaxes(title="第幾次回歸", dtick=1)
    fig.update_yaxes(title="初動銷量（張）", tickformat=",")
    return style(fig, "三團歷次回歸的初動銷量",
                 "YOUNITE 連續 7 次成長到 14.7 萬張，換公司後的 INYUN 掉到 8 萬張　資料：Hanteo（部分為整理值）")


def fig_poca():
    df = pd.read_csv(f"{DATA}/circle_weekly.csv")
    df = df[(df["week_offset"] == 0) & df["weekly_sales"].fillna(0).gt(0)]
    df = df[~((df["group"] == "ONF") & (df["album"].str.contains("Infuse", case=False)))]   # 合作曲，不納入
    s = df.groupby(["group", "album", "release_date", "version"])["weekly_sales"].sum().reset_index()
    s = s.sort_values(["group", "release_date"])
    s["label"] = s["group"] + "｜" + s["album"].str.slice(0, 18)
    order = [l for g in GROUPS for l in s[s["group"] == g]["label"].drop_duplicates()]
    tot = s.groupby("label")["weekly_sales"].transform("sum")
    s["share"] = s["weekly_sales"] / tot * 100
    fig = go.Figure()
    for v in ["小卡專", "普通版"]:
        d = s[s["version"] == v].set_index("label").reindex(order).reset_index()
        fig.add_trace(go.Bar(
            y=d["label"], x=d["share"].fillna(0), name=v, orientation="h",
            marker=dict(color=VERSION_COLOR[v], line=dict(color="white", width=2)),
            customdata=d["weekly_sales"].fillna(0),
            hovertemplate="%{y}<br>" + v + "：%{x:.0f}%（%{customdata:,.0f} 張）<extra></extra>",
        ))
    fig.update_layout(barmode="stack", height=max(420, 34 * len(order) + 160))
    fig.update_xaxes(title="發行首週出貨量占比（%）", range=[0, 100], ticksuffix="%")
    fig.update_yaxes(autorange="reversed", gridcolor="rgba(0,0,0,0)")
    return style(fig, "小卡專 vs 普通版：發行首週出貨量占比",
                 "小卡專（POCA）不附實體 CD，占比越高越可能是為了小卡和簽售而買　資料：Circle Chart（出貨量）")


def fig_daily():
    df = pd.read_csv(f"{DATA}/hanteo_daily.csv")
    df["comeback_album"] = df["comeback_album"].fillna(df["album"])   # 有些列這欄是空的，用 album 補
    df = df.dropna(subset=["daily_sales", "group", "comeback_album"])
    df = df[df["group"].isin(GROUPS)]
    df["comeback_album"] = df["comeback_album"].astype(str)
    df["chart_date"] = pd.to_datetime(df["chart_date"])
    df["key"] = df["group"] + "｜" + df["comeback_album"]
    # 每團只留資料天數最多的那張專輯，讓比較一對一、比較清楚
    best = df.groupby(["group", "key"]).size().reset_index(name="n").sort_values("n").groupby("group").tail(1)["key"]
    df = df[df["key"].isin(best)]
    df["day"] = (df["chart_date"] - df.groupby("key")["chart_date"].transform("min")).dt.days + 1
    df["share"] = df["daily_sales"] / df.groupby("key")["daily_sales"].transform("sum") * 100
    fig = go.Figure()
    dash = ["solid", "dot", "dash"]
    for g in GROUPS:
        for i, k in enumerate(df[df["group"] == g]["key"].drop_duplicates()):
            d = df[df["key"] == k].set_index("day")
            d = d.reindex(range(1, int(d.index.max()) + 1)).rename_axis("day").reset_index()   # 缺的天數留空，線會斷開
            fig.add_trace(go.Scatter(
                x=d["day"], y=d["share"], mode="lines+markers", name=k, connectgaps=False,
                line=dict(color=COLOR[g], width=2, dash=dash[i % 3]), marker=dict(size=8),
                customdata=d["daily_sales"],
                hovertemplate="<b>" + k + "</b><br>第 %{x} 天：%{customdata:,.0f} 張（%{y:.0f}%）<extra></extra>",
            ))
    # 簽售抽選截止日（data/fansign_events.csv，有的話才畫）
    path = f"{DATA}/fansign_events.csv"
    if os.path.exists(path):
        ev = pd.read_csv(path)
        ev = ev[~ev["shop"].astype(str).str.contains("範例")]
        ev["apply_end"] = pd.to_datetime(ev["apply_end"], errors="coerce")
        ev["event_date"] = pd.to_datetime(ev["event_date"], errors="coerce")
        ev["mark"] = ev["apply_end"].fillna(ev["event_date"])          # 沒有截止日就用活動日
        ev["kind"] = ev["apply_end"].notna().map({True: "截止", False: ""})
        firsts = df.groupby("group")["chart_date"].min()
        shown = df["group"].unique()
        counts = {}
        for e in ev.dropna(subset=["mark"]).itertuples():
            if e.group not in shown:
                continue
            day = (e.mark - firsts[e.group]).days + 1
            if day < 1 or day > df["day"].max():
                continue
            fig.add_vline(x=day, line=dict(color=COLOR.get(e.group, "#999"), width=1.5, dash="dot"), opacity=0.7)
            n = counts.get(day, 0); counts[day] = n + 1
            fig.add_annotation(x=day, y=1, yref="paper", yanchor="top", xanchor="left", xshift=3, yshift=-n * 18,
                               showarrow=False, bgcolor="rgba(255,255,255,0.85)",
                               text=f"✦ {e.type}{e.kind}", font=dict(size=11, color=COLOR.get(e.group, "#666")))
        if counts:
            fig.add_trace(go.Scatter(x=[None], y=[None], mode="lines", name="簽售活動日",
                                     line=dict(color="#888", width=1.5, dash="dot")))
    fig.update_xaxes(title="發行後第幾天", dtick=1)
    fig.update_yaxes(title="當天銷量占已收集天數總量（%）", ticksuffix="%")
    return style(fig, "每日銷量節奏：一次衝完 vs 分好幾波",
                 "每團取資料最完整的一張。一個高峰＝首日集中購買；好幾個高峰＝可能跟著簽售截止日分批買<br>線斷開＝當天沒進前 10 名　資料：Hanteo News 每日榜（2025 年中起）")


def _share_bar(df, col, title, subtitle, colors=None, names=None, top=None):
    d = df[df[col].notna()].copy()
    d[col] = d[col].astype(str).replace({"unknown": "無法判斷"})
    if top:
        keep = d[col].value_counts().index[:top]
        d[col] = d[col].where(d[col].isin(keep), "其他")
    t = d.groupby(["group", col]).size().reset_index(name="n")
    t["pct"] = t["n"] / t.groupby("group")["n"].transform("sum") * 100
    cats = t.groupby(col)["n"].sum().sort_values(ascending=False).index.tolist()
    for last in ["其他", "無法判斷"]:
        if last in cats:
            cats.remove(last); cats.append(last)
    palette = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
    fig = go.Figure()
    for i, c in enumerate(cats):
        dd = t[t[col] == c].set_index("group").reindex(GROUPS).reset_index()
        color = (colors or {}).get(c) or {"其他": "#b5b5b5", "無法判斷": "#e2e2e2"}.get(c) or palette[i % 8]
        name = (names or {}).get(c, c)
        fig.add_trace(go.Bar(
            y=dd["group"], x=dd["pct"].fillna(0), name=name, orientation="h",
            marker=dict(color=color, line=dict(color="white", width=2)),
            customdata=dd["n"].fillna(0),
            hovertemplate="%{y}｜" + name + "：%{x:.1f}%（%{customdata:.0f} 則）<extra></extra>",
        ))
    fig.update_layout(barmode="stack", height=380)
    fig.update_xaxes(range=[0, 100], ticksuffix="%", title="占該團留言比例")
    fig.update_yaxes(autorange="reversed", gridcolor="rgba(0,0,0,0)")
    return style(fig, title, subtitle)


def load_comments():
    return pd.read_csv(f"{DATA}/comments_labeled.csv")


def fig_region():
    return _share_bar(load_comments(), "region", "粉絲在哪裡？留言推測地區",
                      "由 Gemini 依語言與內容推測地區，每支 MV 隨機抽 100 則　資料：YouTube 留言", top=7)


def fig_topic():
    return _share_bar(load_comments(), "topic", "粉絲在聊什麼？留言話題分布",
                      "Gemini 分類，人工抽查 30 則：話題準確率 97%　資料：YouTube 留言")


def fig_sentiment():
    return _share_bar(load_comments(), "sentiment", "留言情緒",
                      "Gemini 分類，人工抽查 30 則：情緒準確率 100%　資料：YouTube 留言",
                      colors=SENT_COLOR, names=SENT_NAME)


def fig_fansign():
    ev = pd.read_csv(f"{DATA}/fansign_events.csv")
    ev = ev[~ev["shop"].astype(str).str.contains("範例")]
    ev["event_date"] = pd.to_datetime(ev["event_date"], errors="coerce")
    ev = ev.dropna(subset=["event_date"])
    release = {"Inyun Pt. 1": "2026-05-12"}
    fig = go.Figure()
    notes = []
    for (g, a), d in ev.groupby(["group", "album"]):
        start = pd.Timestamp(release.get(a, d["event_date"].min()))
        d = d.assign(week=((d["event_date"] - start).dt.days // 7) + 1)
        weeks = range(1, int(d["week"].max()) + 1)
        cnt = d.groupby("week").size().reindex(weeks, fill_value=0)
        shops = d.groupby("week")["shop"].apply(lambda x: "、".join(x)).reindex(weeks, fill_value="")
        fig.add_trace(go.Bar(
            x=list(weeks), y=cnt.values, name=f"{g}｜{a}", marker=dict(color=COLOR.get(g, "#888"), line=dict(color="white", width=2)),
            customdata=shops.values, hovertemplate="發行後第 %{x} 週：%{y} 場<br>%{customdata}<extra></extra>",
        ))
        notes.append(f"{g} {a}：共 {len(d)} 場、{d['shop'].nunique()} 家唱片行，"
                     f"從 {d['event_date'].min():%-m/%-d} 辦到 {d['event_date'].max():%-m/%-d}")
    fig.update_xaxes(title="發行後第幾週", dtick=1)
    fig.update_yaxes(title="簽售場數", dtick=1, range=[0, max(t.y.max() for t in fig.data) + 1])
    fig.update_layout(height=430)
    return style(fig, "簽售行事曆：回歸後每週辦幾場簽售",
                 "；".join(notes) + "<br>資料：官方公布行程（人工整理），含 1 場中國簽售")


# 嶄新時期的專輯（官網標題用第幾張 EP 標示）
EP_MAP = {1: "Youni-Birth", 2: "Youni-Q", 3: "Youni-On", 4: "빛: Bit Part.1", 5: "빛: Bit Part.2", 6: "Another"}
CHODONG_KEY = {"Youni-Birth": "Youni-Birth", "Youni-Q": "Youni-Q", "Youni-On": "Youni-On", "빛: Bit Part.1": "Bit Part.1",
               "빛: Bit Part.2": "Bit Part.2", "Another": "Another", "Inyun Pt. 1": "Inyun"}


def fansign_counts():
    """每次回歸辦了幾場簽售（嶄新官網爬蟲＋INYUN 人工整理），加上初動"""
    rows = []
    bn = pd.read_csv(f"{DATA}/brandnew_schedule.csv")
    bn = bn[bn["is_fansign"].astype(str).str.lower() == "true"]
    num = bn["full_title"].str.extract(r"(\d)(?:ST|ND|RD|TH) EP", expand=False).dropna().astype(int)
    for n, c in num.value_counts().sort_index().items():
        if n in EP_MAP:
            rows.append({"album": EP_MAP[n], "fansigns": int(c), "era": "Brandnew Music（官網爬蟲）"})
    try:
        ev = pd.read_csv(f"{DATA}/fansign_events.csv")
        ev = ev[~ev["shop"].astype(str).str.contains("範例") & ~ev["type"].astype(str).str.contains("中國")]
        rows.append({"album": "Inyun Pt. 1", "fansigns": len(ev), "era": "換公司後（人工整理）"})
    except Exception:
        pass
    df = pd.DataFrame(rows)
    cd = load_chodong()
    cd = cd[cd["group"] == "YOUNITE"]
    def find(a):
        key = CHODONG_KEY.get(a, a).lower()
        hit = cd[cd["album"].str.lower().str.contains(key, regex=False)]
        return hit["chodong"].iloc[0] if len(hit) and pd.notna(hit["chodong"].iloc[0]) else None
    df["chodong"] = df["album"].apply(find)
    return df


def fig_fansign_vs_sales():
    df = fansign_counts()
    text = df["chodong"].apply(lambda v: f"初動 {v / 10000:.1f} 萬張" if pd.notna(v) else "初動 無資料")
    colors = [COLOR["YOUNITE"] if "Brandnew" in e else "#7b5cff" for e in df["era"]]
    fig = go.Figure(go.Bar(
        x=df["album"], y=df["fansigns"], text=text, textposition="outside",
        marker=dict(color=colors, line=dict(color="white", width=2)),
        customdata=list(zip(df["era"], df["chodong"].fillna(0))),
        hovertemplate="<b>%{x}</b><br>簽售 %{y} 場<br>初動 %{customdata[1]:,.0f} 張<br>%{customdata[0]}<extra></extra>",
    ))
    fig.update_yaxes(title="國內簽售場數", range=[0, df["fansigns"].max() * 1.25])
    fig.update_xaxes(title="")
    fig.update_layout(height=430, showlegend=False)
    return style(fig, "YOUNITE 每次回歸辦幾場簽售？",
                 "藍色＝Brandnew Music 時期（官網行事曆爬蟲）；紫色＝換公司後的 INYUN（官方行程人工整理）<br>"
                 "只算國內簽售（不含日本活動、中國簽售）；Youni-T、Y 的行程官網沒有記錄　資料：Brandnew Music 官網、Hanteo")


CHARTS = [
    ("chodong", "初動銷量走勢", fig_chodong),
    ("poca", "小卡專比例", fig_poca),
    ("daily", "每日銷量節奏", fig_daily),
    ("fansign", "簽售行事曆", fig_fansign),
    ("fansign_vs_sales", "簽售場數 vs 初動", fig_fansign_vs_sales),
    ("region", "粉絲地區", fig_region),
    ("topic", "留言話題", fig_topic),
    ("sentiment", "留言情緒", fig_sentiment),
]


def make_figures():
    """回傳 {名稱: 圖}，給 Streamlit 用"""
    figs = {}
    for key, name, fn in CHARTS:
        try:
            figs[key] = fn()
        except Exception as e:
            print(f"⚠️ {name} 畫不出來：{e}")
    return figs


def main():
    os.makedirs("charts", exist_ok=True)
    figs = make_figures()
    parts = []
    for key, fig in figs.items():
        fig.write_html(f"charts/{key}.html", include_plotlyjs="cdn")
        parts.append(fig.to_html(full_html=False, include_plotlyjs=False))
        print(f"✅ charts/{key}.html")
    with open("charts/all_charts.html", "w", encoding="utf-8") as f:
        f.write("<html><head><meta charset='utf-8'><script src='https://cdn.plot.ly/plotly-2.35.2.min.js'></script></head>"
                "<body style='max-width:1000px;margin:auto;font-family:sans-serif'>"
                + "<hr style='border:none;border-top:1px solid #eee;margin:30px 0'>".join(parts) + "</body></html>")
    print("\n👉 打開 charts/all_charts.html 可以一次看全部（在 Finder 雙擊，用瀏覽器開）")


if __name__ == "__main__":
    main()