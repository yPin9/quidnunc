"""RSS 來源清單。

每個來源：名稱、網址、語言、預設大類（分類規則判斷不出來時的提示）。
2026-12-06 逐一實測可用；不可用而移除的：NHK World(404)、Yahoo Finance(404)、
BleepingComputer(403)、Focus Taiwan(404)、數位時代(404)、風傳媒(404)、上報(0 則)、聯合要聞(回傳內容解析不到文章)。
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Feed:
    name: str
    url: str
    lang: str  # zh / en
    hint: str  # 預設大類
    aggregator: bool = False  # Google News 等聚合來源：實際媒體名稱取自每則的 <source>


def _gn(q: str) -> str:
    return f"https://news.google.com/rss/search?q={q}&hl=zh-TW&gl=TW&ceid=TW:zh-Hant"


FEEDS: list[Feed] = [
    # 國際
    Feed("BBC World", "https://feeds.bbci.co.uk/news/world/rss.xml", "en", "國際"),
    Feed("DW World", "https://rss.dw.com/rdf/rss-en-world", "en", "國際"),
    Feed("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml", "en", "國際"),
    Feed("The Guardian World", "https://www.theguardian.com/world/rss", "en", "國際"),
    Feed("NPR World", "https://feeds.npr.org/1004/rss.xml", "en", "國際"),
    Feed("中央社 國際", "https://feeds.feedburner.com/rsscna/intworld", "zh", "國際"),
    Feed("自由 國際", "https://news.ltn.com.tw/rss/world.xml", "zh", "國際"),
    # 財經
    Feed("BBC Business", "https://feeds.bbci.co.uk/news/business/rss.xml", "en", "財經"),
    Feed("DW Business", "https://rss.dw.com/rdf/rss-en-bus", "en", "財經"),
    Feed("CNBC Top", "https://search.cnbc.com/rs/search/combinedcms/view.xml"
         "?partnerId=wrss01&id=100003114", "en", "財經"),
    Feed("CNBC Markets", "https://search.cnbc.com/rs/search/combinedcms/view.xml"
         "?partnerId=wrss01&id=20910258", "en", "財經"),
    Feed("MarketWatch", "https://feeds.content.dowjones.io/public/rss/mw_topstories", "en", "財經"),
    Feed("中央社 財經", "https://feeds.feedburner.com/rsscna/finance", "zh", "財經"),
    Feed("自由 財經", "https://news.ltn.com.tw/rss/business.xml", "zh", "財經"),
    Feed("經濟日報", "https://money.udn.com/rssfeed/news/1001/5591?ch=money", "zh", "財經"),
    Feed("鉅亨 台股", "https://news.cnyes.com/rss/v1/news/category/tw_stock", "zh", "財經"),
    # 科技
    Feed("BBC Tech", "https://feeds.bbci.co.uk/news/technology/rss.xml", "en", "科技"),
    Feed("Ars Technica", "https://feeds.arstechnica.com/arstechnica/index", "en", "科技"),
    Feed("The Verge", "https://www.theverge.com/rss/index.xml", "en", "科技"),
    Feed("TechCrunch", "https://techcrunch.com/feed/", "en", "科技"),
    Feed("Wired", "https://www.wired.com/feed/rss", "en", "科技"),
    Feed("The Register", "https://www.theregister.com/headlines.atom", "en", "科技"),
    Feed("中央社 科技", "https://feeds.feedburner.com/rsscna/technology", "zh", "科技"),
    Feed("iThome", "https://www.ithome.com.tw/rss", "zh", "科技"),
    Feed("科技新報", "https://technews.tw/feed/", "zh", "科技"),
    Feed("INSIDE", "https://www.inside.com.tw/feed/rss", "zh", "科技"),
    # 國防
    Feed("Defense News", "https://www.defensenews.com/arc/outboundfeeds/rss/?outputType=xml",
         "en", "國防"),
    Feed("Breaking Defense", "https://breakingdefense.com/feed/", "en", "國防"),
    Feed("The War Zone", "https://www.twz.com/feed", "en", "國防"),
    Feed("Defense One", "https://www.defenseone.com/rss/all/", "en", "國防"),
    Feed("Military Times", "https://www.militarytimes.com/arc/outboundfeeds/rss/?outputType=xml",
         "en", "國防"),
    Feed("USNI News", "https://news.usni.org/feed", "en", "國防"),
    Feed("Google News 國防", _gn("%E5%9C%8B%E9%98%B2+OR+%E5%85%B1%E8%BB%8D+OR+%E8%BB%8D%E5%94%AE"),
         "zh", "國防", aggregator=True),
    # 兩岸
    Feed("Taipei Times", "https://www.taipeitimes.com/xml/index.rss", "en", "兩岸"),
    Feed("中央社 政治", "https://feeds.feedburner.com/rsscna/politics", "zh", "兩岸"),
    Feed("中央社 兩岸", "https://feeds.feedburner.com/rsscna/mainland", "zh", "兩岸"),
    Feed("自由 政治", "https://news.ltn.com.tw/rss/politics.xml", "zh", "兩岸"),
    # 能源與氣候
    Feed("OilPrice", "https://oilprice.com/rss/main", "en", "能源與氣候"),
    Feed("Carbon Brief", "https://www.carbonbrief.org/feed/", "en", "能源與氣候"),
    Feed("Electrek", "https://electrek.co/feed/", "en", "能源與氣候"),
    Feed("Google News 能源", _gn("%E8%83%BD%E6%BA%90+OR+%E9%9B%BB%E5%8A%9B+OR+%E6%B2%B9%E5%83%B9"),
         "zh", "能源與氣候", aggregator=True),
    # 科學與太空
    Feed("BBC Science", "https://feeds.bbci.co.uk/news/science_and_environment/rss.xml",
         "en", "科學與太空"),
    Feed("SpaceNews", "https://spacenews.com/feed/", "en", "科學與太空"),
    Feed("NASA", "https://www.nasa.gov/news-release/feed/", "en", "科學與太空"),
    Feed("Space.com", "https://www.space.com/feeds/all", "en", "科學與太空"),
    Feed("Google News 太空", _gn("%E5%A4%AA%E7%A9%BA+OR+%E7%A7%91%E5%AD%B8%E5%AE%B6"),
         "zh", "科學與太空", aggregator=True),
]
