"""同事件合併與排名（不用 AI）。

合併：同語言、整個事件跨度 48 小時內、標題相似度 >= 門檻的文章歸為同一事件。
- 為避免 A 像 B、B 像 C 而把 A、C 串在一起：新文章須和事件中至少一半的成員有一點相似
  （>= 門檻的 1/4），且和最相似的成員（須為其他媒體）達到門檻。
- 新文章只能透過「其他媒體」的報導加入事件（同一家媒體的系列文不互相合併）；
  同一家媒體相隔 12 小時以上的相似報導（每日油價、每日共機動態）也不併入。
- 中文：去掉標點後取「字元雙字組」；英文：小寫單字（去停用詞、長度 >= 3）。
- 相似度：以 IDF 加權的 Jaccard（罕見詞的共同出現比常見詞更有意義）。
- 依發布時間排序後貪婪合併：每篇文章和候選事件（共用詞的事件）比較，取最相似者。

排名（借鑑 Hacker News）：
- 熱門 = (家數權重 + HN 加分) / (事件經過小時數 + 2) ^ 1.2；家數權重 = 家數^1.5，只有一家時 0.5。
  （原本用 HN 的 1.8 次方與線性家數，實測首頁幾乎全是剛發布的單一來源文章。）
- 精選 = 報導家數最多（同數以 HN 分數排）
- 報導家數以「媒體」計：同一家媒體的不同 RSS（例如自由 國際、自由 財經）只算一家。
"""

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime

# 門檻以 tests/fixtures/cluster_pairs.tsv 校準，見 tools/eval_cluster.py
THRESHOLD = {"zh": 0.22, "en": 0.25}
WINDOW_HOURS = 48       # 整個事件（第一篇到最後一篇）的最大跨度
SAME_OUTLET_GAP_H = 12  # 同一家媒體相隔 12 小時以上的相似報導，視為不同天的例行新聞
GRAVITY = 1.2
SINGLE_WEIGHT = 0.5  # 只有一家報導的事件權重打折
SOURCE_POWER = 1.5   # 報導家數的權重：家數^1.5

# 同一家媒體（或同一集團）的不同名稱：RSS 名稱、Google News 的媒體名稱。
# 比對時不分大小寫、忽略空白，以「開頭相同」判斷。
OUTLET_ALIASES = {
    "自由時報": ["自由"],
    "中央社": ["中央社", "rti中央廣播"],
    "聯合報系": ["經濟日報", "聯合", "udn", "世界新聞網"],
    "中時": ["中時", "中國時報", "工商時報", "旺報", "旺得富", "中天"],
    "鉅亨網": ["鉅亨"],
    "科技新報": ["科技新報", "technews"],
    "CMoney": ["cmoney"],
    "Yahoo": ["yahoo"],
    "鏡傳媒": ["鏡週刊", "鏡新聞"],
    "台視": ["台視"],
    "國防部": ["中華民國國防部", "青年日報", "軍事新聞通訊社"],
    "Sightline": ["defensenews", "militarytimes", "c4isrnet"],  # 同集團，標題常完全相同
    "BBC": ["bbc"], "DW": ["dw"], "CNBC": ["cnbc"], "The Guardian": ["theguardian"],
    "Google News": ["googlenews"],
    "NYT": ["nyt", "thenewyorktimes", "紐約時報"],
    "Bloomberg": ["bloomberg", "彭博"],
    "SCMP": ["scmp", "southchinamorningpost", "南華早報"],
    "CGTN": ["cgtn"],
    "公視": ["公視", "pts"],
    "RFI": ["rfi", "法廣"],
    "NPR": ["npr"],
    "關鍵評論網": ["關鍵評論網", "tnl"],
    "東森": ["ettoday", "東森"],
    "TVBS": ["tvbs"],
    "三立": ["三立", "setn"],
}
_ALIAS = sorted(((p.lower().replace(" ", ""), name) for name, ps in OUTLET_ALIASES.items()
                 for p in ps), key=lambda x: -len(x[0]))

EN_STOP = set("""
the and for with from that this into over after about amid says said will would could
its are was were has have had not but you your their they them his her new how why what
who when where than more most just also been being out off top our can may one two
""".split())
_SEG = re.compile(r"[0-9A-Za-z一-鿿]+")
_WORD = re.compile(r"[a-z0-9][a-z0-9'\-]+")
_SUFFIX = re.compile(r"\s*[|｜]\s*[^|｜]{0,20}$")  # Google News 標題尾巴「| 中央社 | 新聞」


def outlet(source: str) -> str:
    key = source.lower().replace(" ", "")
    for prefix, name in _ALIAS:
        if key.startswith(prefix):
            return name
    return source


def clean_title(title: str) -> str:
    t = title
    for _ in range(3):
        t2 = _SUFFIX.sub("", t)
        if t2 == t or len(t2) < 8:
            break
        t = t2
    return t


def tokens(title: str, lang: str) -> set[str]:
    t = clean_title(title)
    if lang == "zh":
        out = set()
        for seg in _SEG.findall(t):
            if re.fullmatch(r"[0-9A-Za-z]+", seg):
                if len(seg) >= 2:
                    out.add(seg.lower())
                continue
            out.update(seg[i : i + 2] for i in range(len(seg) - 1))
        return out
    return {w for w in _WORD.findall(t.lower()) if len(w) >= 3 and w not in EN_STOP}


def idf_table(token_sets: list[set[str]]) -> dict[str, float]:
    n = len(token_sets) or 1
    df = Counter(tok for s in token_sets for tok in s)
    return {tok: math.log((n + 1) / (c + 1)) + 1 for tok, c in df.items()}


def similarity(a: set[str], b: set[str], idf: dict[str, float]) -> float:
    if not a or not b:
        return 0.0
    inter = sum(idf.get(t, 1.0) for t in a & b)
    union = sum(idf.get(t, 1.0) for t in a | b)
    return inter / union if union else 0.0


@dataclass
class Event:
    lang: str
    members: list[dict] = field(default_factory=list)
    toks: list[set[str]] = field(default_factory=list)
    vocab: set[str] = field(default_factory=set)


def _ts(iso: str) -> float:
    return datetime.fromisoformat(iso).timestamp()


def cluster(articles: list[dict]) -> list[list[dict]]:
    """articles 需要 title、lang、published_at。回傳事件（文章清單）的清單。"""
    arts = sorted(articles, key=lambda a: a["published_at"])
    toks = [tokens(a["title"], a["lang"]) for a in arts]
    idf = {lang: idf_table([t for a, t in zip(arts, toks, strict=True) if a["lang"] == lang])
           for lang in {a["lang"] for a in arts}}
    events: list[Event] = []
    index: dict[tuple[str, str], set[int]] = defaultdict(set)  # (lang, token) -> 事件編號
    for a, t in zip(arts, toks, strict=True):
        lang, ts = a["lang"], _ts(a["published_at"])
        best, best_sim = None, 0.0
        cands = set().union(*(index.get((lang, tok), set()) for tok in t)) if t else set()
        src = outlet(a["source"])
        thr = THRESHOLD.get(lang, 0.3)
        for ei in cands:
            e = events[ei]
            if ts - _ts(e.members[0]["published_at"]) > WINDOW_HOURS * 3600:
                continue
            if any(outlet(m["source"]) == src
                   and ts - _ts(m["published_at"]) > SAME_OUTLET_GAP_H * 3600
                   for m in e.members):
                continue
            sims = [similarity(t, et, idf[lang]) for et in e.toks]
            if sum(x >= thr / 4 for x in sims) * 2 < len(sims):
                continue
            # 只能透過「其他媒體」的報導加入：同一家媒體的系列文（例如整排優惠碼文章）不互相合併
            others = [x for x, m in zip(sims, e.members, strict=True)
                      if outlet(m["source"]) != src]
            if not others:
                continue
            sim = max(others)
            if sim > best_sim:
                best, best_sim = ei, sim
        if best is not None and best_sim >= thr:
            e = events[best]
        else:
            events.append(Event(lang))
            best = len(events) - 1
            e = events[best]
        e.members.append(a)
        e.toks.append(t)
        for tok in t:
            index[(lang, tok)].add(best)
    return [e.members for e in events]


def source_weight(n: int) -> float:
    return SINGLE_WEIGHT if n <= 1 else n ** SOURCE_POWER


def hn_bonus(points: int | None) -> float:
    return math.log2(1 + (points or 0) / 50)


_NORM = re.compile(r"[\W_]+")


def counted_outlets(members: list[dict]) -> set[str]:
    """報導家數用的媒體集合。不同媒體一字不差的標題視為轉載（例如 Yahoo、聚財網轉載
    中央社或自由的稿），只算最早發布的那一家。"""
    first_by_title: dict[str, dict] = {}
    for m in sorted(members, key=lambda m: m["published_at"]):
        key = _NORM.sub("", clean_title(m["title"])).lower()
        first_by_title.setdefault(key, m)
    return {outlet(m["source"]) for m in first_by_title.values()}


def summarize(members: list[dict], now_ts: float) -> dict:
    """把一個事件的文章整理成事件資料與分數。"""
    outlets = counted_outlets(members)
    first = min(m["published_at"] for m in members)
    last = max(m["published_at"] for m in members)
    hn = max((m.get("hn_points") or 0) for m in members)
    hn_comments = max((m.get("hn_comments") or 0) for m in members)
    cats = Counter()
    topics = Counter()
    for m in members:
        cs = [c for c in (m.get("categories") or "").split("|") if c]
        if cs:
            cats[cs[0]] += 2
            for c in cs[1:]:
                cats[c] += 1
        topics.update(t for t in (m.get("topics") or "").split("|") if t)
    # 代表標題：最早報導、且優先選非聚合來源
    rep = min(members, key=lambda m: (m["source"] != m.get("feed"), m["published_at"]))
    age_h = max(0.0, (now_ts - _ts(first)) / 3600)
    n = len(outlets)
    return {
        "title": clean_title(rep["title"]),
        "url": rep["url"],
        "lang": rep["lang"],
        "category": cats.most_common(1)[0][0] if cats else "其他",
        "categories": "|".join(c for c, _ in cats.most_common(3)),
        "topics": "|".join(t for t, _ in topics.most_common(5)),
        "n_sources": n,
        "n_articles": len(members),
        "outlets": "|".join(sorted(outlets)),
        "first_seen": first,
        "last_seen": last,
        "hn_points": hn,
        "hn_comments": hn_comments,
        "score_hot": (source_weight(n) + hn_bonus(hn)) / (age_h + 2) ** GRAVITY,
        "score_best": n + hn_bonus(hn) / 10,
    }
