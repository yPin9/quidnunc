"""RSS 來源清單。

每個來源：名稱、網址、語言、預設大類（分類規則判斷不出來時的提示）。
2026-12-06 逐一實測可用；不可用而移除的：NHK World(404)、Yahoo Finance(404)、
BleepingComputer(403)、Focus Taiwan(404)、數位時代(404)、風傳媒(404)、上報(0 則)、
聯合要聞(回傳內容解析不到文章)。
2026-12-07 擴充（5bo.10）：再實測 80 個候選，加入近 3 天有文章的。未加入的：
自由 健康/環境資訊中心/元氣網/康健/運動視界(404)、聯合 即時/社會/運動、ETtoday 即時/新聞/星光、
NYT Sports、Nikkei Asia(解析不到文章)、天下雜誌(最新 2021)、WSJ 三個(最新 2025-01)、
Xinhua(最新 2018)、Krebs on Security(近 3 天沒有文章)。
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

    # ── 2026-12-07 擴充 ──
    # 台灣
    Feed("公視新聞", "https://news.pts.org.tw/xml/newsfeed.xml", "zh", "兩岸"),
    Feed("Yahoo 新聞", "https://tw.news.yahoo.com/rss", "zh", "兩岸"),
    Feed("關鍵評論網", "https://feeds.feedburner.com/TheNewsLens", "zh", "國際"),
    Feed("報導者", "https://www.twreporter.org/a/rss2.xml", "zh", "社會與法治"),
    Feed("中央社 社會", "https://feeds.feedburner.com/rsscna/social", "zh", "社會與法治"),
    Feed("中央社 地方", "https://feeds.feedburner.com/rsscna/local", "zh", "社會與法治"),
    Feed("中央社 生活", "https://feeds.feedburner.com/rsscna/lifehealth", "zh", "健康與醫療"),
    Feed("中央社 運動", "https://feeds.feedburner.com/rsscna/sport", "zh", "運動"),
    Feed("中央社 文化", "https://feeds.feedburner.com/rsscna/culture", "zh", "娛樂與文化"),
    Feed("自由 社會", "https://news.ltn.com.tw/rss/society.xml", "zh", "社會與法治"),
    Feed("自由 生活", "https://news.ltn.com.tw/rss/life.xml", "zh", "社會與法治"),
    Feed("自由 體育", "https://news.ltn.com.tw/rss/sports.xml", "zh", "運動"),
    Feed("自由 娛樂", "https://news.ltn.com.tw/rss/entertainment.xml", "zh", "娛樂與文化"),
    Feed("Heho健康", "https://heho.com.tw/feed", "zh", "健康與醫療"),
    Feed("Google News 健康", _gn("%E5%81%A5%E5%BA%B7+OR+%E9%86%AB%E7%99%82+OR+%E7%96%BE%E7%97%85"),
         "zh", "健康與醫療", aggregator=True),
    Feed("Google News 運動", _gn("%E4%B8%AD%E8%81%B7+OR+NBA+OR+MLB+OR+%E6%A3%92%E7%90%83"),
         "zh", "運動", aggregator=True),
    Feed("Google News 社會",
         _gn("%E5%9C%B0%E6%AA%A2%E7%BD%B2+OR+%E6%B3%95%E9%99%A2+OR+%E5%88%A4%E6%B1%BA"),
         "zh", "社會與法治", aggregator=True),
    # 華文國際媒體
    Feed("BBC 中文", "https://feeds.bbci.co.uk/zhongwen/trad/rss.xml", "zh", "國際"),
    Feed("DW 中文", "https://rss.dw.com/rdf/rss-chi-all", "zh", "國際"),
    Feed("RFI 中文", "https://www.rfi.fr/tw/rss", "zh", "國際"),
    # 國際主流
    Feed("NYT World", "https://rss.nytimes.com/services/xml/rss/nyt/World.xml", "en", "國際"),
    Feed("NYT Business", "https://rss.nytimes.com/services/xml/rss/nyt/Business.xml", "en", "財經"),
    Feed("NYT Technology", "https://rss.nytimes.com/services/xml/rss/nyt/Technology.xml",
         "en", "科技"),
    Feed("NYT Health", "https://rss.nytimes.com/services/xml/rss/nyt/Health.xml", "en",
         "健康與醫療"),
    Feed("NYT Arts", "https://rss.nytimes.com/services/xml/rss/nyt/Arts.xml", "en", "娛樂與文化"),
    Feed("Bloomberg Markets", "https://feeds.bloomberg.com/markets/news.rss", "en", "財經"),
    Feed("Bloomberg Politics", "https://feeds.bloomberg.com/politics/news.rss", "en", "國際"),
    Feed("FT", "https://www.ft.com/rss/home", "en", "財經"),
    Feed("France 24", "https://www.france24.com/en/rss", "en", "國際"),
    Feed("Sky News World", "https://feeds.skynews.com/feeds/rss/world.xml", "en", "國際"),
    Feed("BBC Health", "https://feeds.bbci.co.uk/news/health/rss.xml", "en", "健康與醫療"),
    Feed("BBC Sport", "https://feeds.bbci.co.uk/sport/rss.xml", "en", "運動"),
    Feed("BBC Entertainment", "https://feeds.bbci.co.uk/news/entertainment_and_arts/rss.xml",
         "en", "娛樂與文化"),
    Feed("The Guardian Sport", "https://www.theguardian.com/sport/rss", "en", "運動"),
    Feed("The Guardian Culture", "https://www.theguardian.com/culture/rss", "en", "娛樂與文化"),
    Feed("The Guardian Society", "https://www.theguardian.com/society/rss", "en", "社會與法治"),
    Feed("NPR Health", "https://feeds.npr.org/1128/rss.xml", "en", "健康與醫療"),
    Feed("STAT News", "https://www.statnews.com/feed/", "en", "健康與醫療"),
    Feed("ESPN", "https://www.espn.com/espn/rss/news", "en", "運動"),
    Feed("Variety", "https://variety.com/feed/", "en", "娛樂與文化"),
    # 中國與亞洲
    Feed("SCMP China", "https://www.scmp.com/rss/91/feed", "en", "國際"),
    Feed("SCMP Asia", "https://www.scmp.com/rss/2/feed", "en", "國際"),
    Feed("Japan Times", "https://www.japantimes.co.jp/feed/", "en", "國際"),
    Feed("Yonhap", "https://en.yna.co.kr/RSS/news.xml", "en", "國際"),
    Feed("Korea Herald", "https://www.koreaherald.com/rss/newsAll", "en", "國際"),
    Feed("CGTN World", "https://www.cgtn.com/subscribe/rss/section/world.xml", "en", "國際"),
    Feed("CGTN China", "https://www.cgtn.com/subscribe/rss/section/china.xml", "en", "國際"),
    Feed("The Diplomat", "https://thediplomat.com/feed/", "en", "國際"),
    Feed("CNA Singapore", "https://www.channelnewsasia.com/rssfeeds/8395986", "en", "國際"),
    Feed("Hong Kong Free Press", "https://hongkongfp.com/feed/", "en", "國際"),
    # 專業領域
    Feed("War on the Rocks", "https://warontherocks.com/feed/", "en", "國防"),
    Feed("Naval News", "https://www.navalnews.com/feed/", "en", "國防"),
    Feed("Tom's Hardware", "https://www.tomshardware.com/feeds/all", "en", "科技"),
    Feed("EE Times", "https://www.eetimes.com/feed/", "en", "科技"),
    Feed("The Hacker News", "https://feeds.feedburner.com/TheHackersNews", "en", "科技"),
    Feed("SecurityWeek", "https://www.securityweek.com/feed/", "en", "科技"),
    Feed("Utility Dive", "https://www.utilitydive.com/feeds/news/", "en", "能源與氣候"),
    Feed("CleanTechnica", "https://cleantechnica.com/feed/", "en", "能源與氣候"),
    Feed("Federal Reserve", "https://www.federalreserve.gov/feeds/press_all.xml", "en", "財經"),
    Feed("Nature News", "https://www.nature.com/nature.rss", "en", "科學與太空"),
    Feed("Phys.org", "https://phys.org/rss-feed/", "en", "科學與太空"),
]
