"""合併與排名測試。標題取自 2026-12-06 實際抓到的新聞。"""

import time
from datetime import UTC, datetime, timedelta

from stockdash.news import cluster as C

T0 = datetime(2026, 12, 6, 0, 0, tzinfo=UTC)

# 背景文章：讓 IDF 有意義（常見詞權重較低）
BACKGROUND_ZH = [
    "鴻海11月營收1.26兆元創同期新高", "中油宣布下週油價凍漲", "福建隧道火燒車 濃煙已奪26命",
    "賴總統出席活動", "台股今日小漲", "國防部證實明年擴大教召", "比特幣續跌重挫",
    "AWS蓋機房像寫軟體", "南韓內政部長提名人失言惹議", "卓榮泰不副署普發",
]
BACKGROUND_EN = [
    "Ford recalls cars over carbon monoxide leaks", "OpenAI annualized revenue hovers at $50B",
    "Riots in Indonesia kill at least 64", "Bitcoin drop triggers chart pattern",
    "Windows 11 counts past 9999", "Electrify America gears up for 800 kW charging",
]


def art(title, lang, source, hours=0.0, **kw):
    return {"title": title, "lang": lang, "source": source, "feed": source,
            "url": f"http://x/{abs(hash((title, source)))}",
            "published_at": (T0 + timedelta(hours=hours)).isoformat(), **kw}


def background():
    return ([art(t, "zh", f"bg{i}", hours=i) for i, t in enumerate(BACKGROUND_ZH)]
            + [art(t, "en", f"bgen{i}", hours=i) for i, t in enumerate(BACKGROUND_EN)])


def event_of(events, title):
    return next(e for e in events if any(m["title"] == title for m in e))


def test_same_event_zh_merges():
    a = art("川普預告140億對台軍售 將做決定", "zh", "自由 國際")
    b = art("被問對台140億美元軍售案川普：將做決定- 國際", "zh", "華視新聞網", 3)
    ev = C.cluster(background() + [a, b])
    assert event_of(ev, a["title"]) is event_of(ev, b["title"])


def test_same_event_en_merges():
    a = art("Nidal Hasan executed by firing squad at Fort Hood", "en", "Military Times")
    b = art("US Army executes Nidal Hasan by firing squad at Fort Hood", "en", "Al Jazeera", 2)
    ev = C.cluster(background() + [a, b])
    assert event_of(ev, a["title"]) is event_of(ev, b["title"])


def test_related_but_different_events_stay_apart():
    a = art("美軍印太司令：中國公然測試太空武器 揭開太空戰面紗", "zh", "中央社 國際")
    b = art("太空軍備競賽升溫！德擬砸2400億建立太空作戰能力", "zh", "Yahoo新聞", 1)
    c = art("Nvidia delays 10-Q report, investigates ex-sales chief", "en", "CNBC Top")
    d = art("Nvidia flags Taiwan chip shipments in compliance review", "en", "Taipei Times", 1)
    ev = C.cluster(background() + [a, b, c, d])
    assert event_of(ev, a["title"]) is not event_of(ev, b["title"])
    assert event_of(ev, c["title"]) is not event_of(ev, d["title"])


def test_window_and_language_separate():
    a = art("川普預告140億對台軍售 將做決定", "zh", "自由 國際")
    late = art("川普預告140億對台軍售 將做決定", "zh", "中央社 國際", hours=60)
    en = art("Trump says he will decide on $14 billion Taiwan arms sale", "en", "Reuters", 1)
    ev = C.cluster(background() + [a, late, en])
    assert event_of(ev, a["title"]) is not event_of(ev, en["title"])
    assert len([e for e in ev if any(m["title"] == a["title"] for m in e)]) == 2


def test_outlet_normalization_counts_one_outlet():
    assert C.outlet("自由 國際") == C.outlet("自由時報") == C.outlet("自由財經") == "自由時報"
    assert C.outlet("BBC World") == C.outlet("BBC Business") == "BBC"
    assert C.outlet("TechNews 科技新報") == C.outlet("科技新報") == "科技新報"
    assert C.outlet("UDN") == C.outlet("經濟日報") == C.outlet("世界新聞網") == "聯合報系"
    assert C.outlet("旺得富理財網") == C.outlet("工商時報") == "中時"
    assert C.outlet("Defense News") == C.outlet("Military Times")
    assert C.outlet("Ars Technica") == "Ars Technica"
    members = [art("x1", "zh", "自由 國際"), art("x2", "zh", "自由時報"),
               art("x3", "zh", "中央社 政治")]  # 標題不同（相同標題會被視為轉載）
    assert C.summarize(members, time.time())["n_sources"] == 2


def test_clean_title_strips_google_news_suffix():
    assert C.clean_title("美軍印太司令：中國首度測試從軌道衛星發射武器| 中央社 | 新聞") == \
        "美軍印太司令：中國首度測試從軌道衛星發射武器"


def test_hot_score_prefers_more_sources_and_fresher():
    now = (T0 + timedelta(hours=10)).timestamp()
    many = [art(f"a{i}", "zh", s, hours=8)
            for i, s in enumerate(("中央社", "自由時報", "UDN", "Yahoo"))]
    few = [art("b", "zh", "中央社", hours=8)]
    old = [art(f"c{i}", "zh", s, hours=-30)
           for i, s in enumerate(("中央社", "自由時報", "UDN", "Yahoo"))]
    s_many, s_few, s_old = (C.summarize(m, now)["score_hot"] for m in (many, few, old))
    assert s_many > s_few and s_many > s_old
    # 2 家、6 小時前的事件，排在剛發布 1 小時的單一來源文章前面
    two = C.summarize([art(f"d{i}", "zh", s, hours=4)
                       for i, s in enumerate(("中央社", "自由時報"))], now)
    fresh = C.summarize([art("e", "zh", "中央社", hours=9)], now)
    assert two["score_hot"] > fresh["score_hot"]


def test_hn_points_add_to_score():
    now = (T0 + timedelta(hours=1)).timestamp()
    plain = C.summarize([art("a", "en", "Ars Technica")], now)
    hot = C.summarize([art("a", "en", "Hacker News", hn_points=800)], now)
    assert hot["score_hot"] > plain["score_hot"] and hot["hn_points"] == 800


def test_category_majority_and_representative_prefers_direct_rss():
    members = [
        art("中國測試太空武器", "zh", "Newtalk新聞", 0, categories="國防|科學與太空",
            feed="Google News 國防"),
        art("中國公然測試太空武器", "zh", "中央社 國際", 1, categories="國防"),
        art("太空武器", "zh", "自由 國際", 2, categories="國際|國防"),
    ]
    s = C.summarize(members, time.time())
    assert s["category"] == "國防"
    assert s["title"] == "中國公然測試太空武器"  # 直接 RSS 優先於聚合來源


def test_event_span_limited_from_first_article():
    """每篇只和前一篇相隔 30 小時，但整個事件不能超過 48 小時。"""
    t = "美中俄太空軍備競賽升溫 北約示警"
    arts = [art(t, "zh", src, hours=h) for src, h in (("中央社 國際", 0), ("自由 國際", 30),
                                                      ("UDN", 60))]
    ev = C.cluster(background() + arts)
    first = event_of(ev, t)
    assert arts[0] in first and arts[2] not in first


def test_no_chaining_through_bridge_article():
    """大事件吸進一篇沾邊的文章 B 後，只像 B 的 C 不能再被串進來。"""
    core = [art(t, "zh", src, h) for t, src, h in (
        ("美軍印太司令：中國公然測試太空武器 揭開太空戰面紗", "中央社 國際", 0),
        ("美軍印太司令：中國首度測試太空軌道武器 太空戰爭面紗已揭開", "自由 國際", 1),
        ("中國高調測試太空武器 美印太司令：明目張膽讓我很驚訝", "UDN", 2),
    )]
    b = art("中國測試太空武器揭開太空戰面紗 德國擬砸2400億建立太空作戰能力", "zh", "Yahoo新聞", 3)
    c = art("德國擬砸2400億建立太空作戰能力 國防部長宣布新軍種", "zh", "公視新聞", 4)
    ev = C.cluster(background() + core + [b, c])
    assert b in event_of(ev, core[0]["title"])  # B 確實被併入（否則這個測試沒有意義）
    assert event_of(ev, core[0]["title"]) is not event_of(ev, c["title"])


def test_same_outlet_daily_reports_not_merged():
    """同一家媒體每天的例行報導（共機動態）不是同一事件；同一家媒體的系列文也不互相合併。"""
    d1 = art("中共解放軍臺海周邊海、空域動態", "zh", "中華民國國防部- 全球資訊網")
    d2 = art("中共解放軍臺海周邊海、空域動態", "zh", "青年日報", 24)
    p1 = art("Surfshark Promo Codes: 87% Off | December 2026", "en", "Wired")
    p2 = art("30% Off Canon Promo Codes | December 2026", "en", "Wired")
    ev = C.cluster(background() + [d1, d2, p1, p2])
    assert not any(d1 in e and d2 in e for e in ev)
    assert event_of(ev, p1["title"]) is not event_of(ev, p2["title"])


def test_identical_titles_from_different_outlets_count_once():
    """轉載（一字不差的標題）只算最早的那一家；不同寫法的報導照常各算一家。"""
    t = "胡德堡13死槍擊案兇手遭行刑隊槍決 美軍65年來首度執行死刑"
    members = [art(t, "zh", "自由 國際", 0), art(t, "zh", "Yahoo 新聞", 1),
               art(t + "| 國際", "zh", "聚財網", 2),  # 只多了 Google News 尾巴，也算轉載
               art("美軍65年首次執行死刑 胡德堡13死槍擊案凶手伏法", "zh", "中央社 國際", 3)]
    s = C.summarize(members, time.time())
    assert s["n_sources"] == 2 and s["outlets"] == "中央社|自由時報"
    assert s["n_articles"] == 4
    assert C.outlet("TNL The News Lens 關鍵評論網") == C.outlet("關鍵評論網")
    assert C.outlet("ETtoday健康雲") == C.outlet("ETtoday新聞雲") == C.outlet("東森新聞")
    assert C.outlet("TVBS 健康2.0") == C.outlet("TVBS新聞")
    assert C.outlet("Guardian Travel") == C.outlet("The Guardian World") == "The Guardian"
    assert C.outlet("BlockTempo 動區動趨") == C.outlet("動區動趨")
    assert C.outlet("巴哈姆特電玩資訊站") == C.outlet("巴哈姆特 GNN")
    assert C.outlet("U-CAR新聞") == C.outlet("U-CAR") and C.outlet("纽约时报中文网") == "NYT"
    assert C.outlet("GNN 新聞網") != C.outlet("巴哈姆特 GNN")
