"""RSS 來源清單。

每個來源：名稱、網址、語言、預設大類（分類規則判斷不出來時的提示）。
2026-12-06 逐一實測可用；不可用而移除的：NHK World(404)、Yahoo Finance(404)、
BleepingComputer(403)、Focus Taiwan(404)、數位時代(404)、風傳媒(404)、上報(0 則)、
聯合要聞(回傳內容解析不到文章)。
2026-12-07 擴充（5bo.10）：再實測 80 個候選，加入近 3 天有文章的。未加入的：
自由 健康/環境資訊中心/元氣網/康健/運動視界(404)、聯合 即時/社會/運動、ETtoday 即時/新聞/星光、
NYT Sports、Nikkei Asia(解析不到文章)、天下雜誌(最新 2021)、WSJ 三個(最新 2025-01)、
Xinhua(最新 2018)、Krebs on Security(近 3 天沒有文章)。
2026-12-07 第二次擴充（5bo.14，8 個新大類）：實測 49 個候選。未加入的：自由 消費/自由 地產/
食力/U-CAR/親子天下(404)、Inman/Autoblog(403)、CoinDesk(429)、VentureBeat AI(最新 2026-08)、
EdSurge/MIT Tech Review AI(近 3 天只有 1 則)、Google News 加密(中文已有動區、鏈新聞，
減少對 Google News 的請求)、Eurogamer(遊戲來源已足夠)、TechCrunch AI/The Verge AI(
與既有 TechCrunch、The Verge 文章重複，已由主來源收錄)、經理人(RSS 只列當天文章，
過午夜為空，審查後移除)。
2026-12-15 第三次擴充：實測 44 個候選，加入 30 個近期有更新的（深度報導、科學、AI、台灣）。
未加入的：
中央廣播電台/TVBS/端傳媒/信傳媒(404)、財新 Caixin(403)、商業周刊/今周刊/The Real Deal/
Yahoo 房地產(解析不到文章)、WHO(最新 2026-10)、Labor Notes/Import AI(近一週沒有文章)、
Google AI Blog(近 3 天沒有文章)、科技新報 AI(主來源已收錄)。
2026-12-15 第四次擴充：再實測 44 個，加入 18 個（科技社群、各地區、科學健康經濟）。未加入的：
NHK World/共同社/Nippon.com/Kyiv Independent/聯合早報/遠見/獨立評論@天下/鳴人堂/T客邦(404)、
IMF(403)、Nikkei Asia/美國之音/總統府/中央銀行(解析不到文章)、Undark/Calculated Risk/
Knowable(近期沒有文章)；台灣事實查核、行政院、工商時報、MoneyDJ 與運動娛樂來源暫不加入。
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
    # ── 2026-12-07 新大類來源（5bo.14）──
    # 生活與消費
    Feed("Google News 生活消費",
         _gn("%E7%BE%8E%E9%A3%9F+OR+%E6%97%85%E9%81%8A+OR+%E7%99%BE%E8%B2%A8+OR+%E7%89%A9%E5%83%B9+OR+%E5%84%AA%E6%83%A0"),
         "zh", "生活與消費", aggregator=True),
    Feed("Guardian Travel", "https://www.theguardian.com/travel/rss", "en", "生活與消費"),
    Feed("Guardian Food", "https://www.theguardian.com/food/rss", "en", "生活與消費"),
    Feed("Skift", "https://skift.com/feed/", "en", "生活與消費"),
    Feed("The Points Guy", "https://thepointsguy.com/feed/", "en", "生活與消費"),
    # 房地產
    Feed("Google News 房地產",
         _gn("%E6%88%BF%E5%83%B9+OR+%E6%88%BF%E5%B8%82+OR+%E6%89%93%E6%88%BF+OR+%E5%BB%BA%E6%A1%88+OR+%E6%88%BF%E8%B2%B8"),
         "zh", "房地產", aggregator=True),
    Feed("HousingWire", "https://www.housingwire.com/feed/", "en", "房地產"),
    Feed("Guardian Housing", "https://www.theguardian.com/society/housing/rss", "en", "房地產"),
    # 交通與汽車
    Feed("Google News 汽車交通",
         _gn("%E6%B1%BD%E8%BB%8A+OR+%E9%9B%BB%E5%8B%95%E8%BB%8A+OR+%E6%96%B0%E8%BB%8A+OR+%E9%AB%98%E9%90%B5+OR+%E8%88%AA%E7%A9%BA%E5%85%AC%E5%8F%B8"),
         "zh", "交通與汽車", aggregator=True),
    Feed("InsideEVs", "https://insideevs.com/rss/news/all/", "en", "交通與汽車"),
    Feed("Car and Driver", "https://www.caranddriver.com/rss/all.xml/", "en", "交通與汽車"),
    Feed("Simple Flying", "https://simpleflying.com/feed/", "en", "交通與汽車"),
    # 教育
    Feed("Google News 教育",
         _gn("%E6%95%99%E8%82%B2%E9%83%A8+OR+%E5%AD%B8%E6%B8%AC+OR+%E5%A4%A7%E5%AD%B8+OR+%E6%A0%A1%E5%9C%92+OR+%E6%95%99%E5%B8%AB"),
         "zh", "教育", aggregator=True),
    Feed("Guardian Education", "https://www.theguardian.com/education/rss", "en", "教育"),
    Feed("Inside Higher Ed", "https://www.insidehighered.com/rss.xml", "en", "教育"),
    Feed("Hechinger Report", "https://hechingerreport.org/feed/", "en", "教育"),
    # AI
    Feed("Google News AI",
         _gn("%E4%BA%BA%E5%B7%A5%E6%99%BA%E6%85%A7+OR+%E7%94%9F%E6%88%90%E5%BC%8FAI+OR+ChatGPT+OR+AI%E6%A8%A1%E5%9E%8B"),
         "zh", "AI", aggregator=True),
    Feed("The Decoder", "https://the-decoder.com/feed/", "en", "AI"),
    # 加密貨幣
    Feed("動區動趨", "https://www.blocktempo.com/feed/", "zh", "加密貨幣"),
    Feed("鏈新聞", "https://abmedia.io/feed", "zh", "加密貨幣"),
    Feed("Cointelegraph", "https://cointelegraph.com/rss", "en", "加密貨幣"),
    Feed("Decrypt", "https://decrypt.co/feed", "en", "加密貨幣"),
    Feed("The Block", "https://www.theblock.co/rss.xml", "en", "加密貨幣"),
    # 職場與勞動
    Feed("Google News 職場",
         _gn("%E5%8B%9E%E5%8B%95%E9%83%A8+OR+%E8%96%AA%E8%B3%87+OR+%E5%B0%B1%E6%A5%AD+OR+%E8%A3%81%E5%93%A1+OR+%E5%8B%9E%E5%B7%A5"),
         "zh", "職場與勞動", aggregator=True),
    Feed("HR Dive", "https://www.hrdive.com/feeds/news/", "en", "職場與勞動"),
    Feed("Guardian Work", "https://www.theguardian.com/money/work-and-careers/rss", "en",
         "職場與勞動"),
    # 遊戲與動漫
    Feed("巴哈姆特 GNN", "https://gnn.gamer.com.tw/rss.xml", "zh", "遊戲與動漫"),
    Feed("4Gamers", "https://www.4gamers.com.tw/rss/latest-news", "zh", "遊戲與動漫"),
    Feed("Polygon", "https://www.polygon.com/rss/index.xml", "en", "遊戲與動漫"),
    Feed("Kotaku", "https://kotaku.com/rss", "en", "遊戲與動漫"),
    Feed("Anime News Network", "https://www.animenewsnetwork.com/all/rss.xml", "en", "遊戲與動漫"),
    Feed("GamesIndustry.biz", "https://www.gamesindustry.biz/feed", "en", "遊戲與動漫"),
    # ── 2026-12-15 擴充 ──
    # 國際與深度報導（The Economist 有付費牆：標題與摘要可用，頁內全文多半失敗）
    Feed("The Economist World", "https://www.economist.com/the-world-this-week/rss.xml", "en",
         "國際"),
    Feed("The Economist Finance", "https://www.economist.com/finance-and-economics/rss.xml",
         "en", "財經"),
    Feed("The Economist Science", "https://www.economist.com/science-and-technology/rss.xml",
         "en", "科學與太空"),
    Feed("ProPublica", "https://www.propublica.org/feeds/propublica/main", "en", "社會與法治"),
    Feed("Semafor", "https://www.semafor.com/rss.xml", "en", "國際"),
    Feed("Axios", "https://api.axios.com/feed/", "en", "國際"),
    Feed("Politico", "https://rss.politico.com/politics-news.xml", "en", "國際"),
    Feed("The Conversation", "https://theconversation.com/global/articles.atom", "en",
         "科學與太空"),
    # 科學、科技與氣候
    Feed("Quanta Magazine", "https://www.quantamagazine.org/feed/", "en", "科學與太空"),
    Feed("New Scientist", "https://www.newscientist.com/feed/home/", "en", "科學與太空"),
    Feed("Science News", "https://www.sciencenews.org/feed", "en", "科學與太空"),
    Feed("IEEE Spectrum", "https://spectrum.ieee.org/feeds/feed.rss", "en", "科技"),
    Feed("MIT Technology Review", "https://www.technologyreview.com/feed/", "en", "科技"),
    Feed("404 Media", "https://www.404media.co/rss/", "en", "科技"),
    Feed("Rest of World", "https://restofworld.org/feed/latest/", "en", "科技"),
    Feed("Inside Climate News", "https://insideclimatenews.org/feed/", "en", "能源與氣候"),
    Feed("Grist", "https://grist.org/feed/", "en", "能源與氣候"),
    # AI（OpenAI、DeepMind 是官方消息，帶公關性質）
    Feed("Simon Willison", "https://simonwillison.net/atom/everything/", "en", "AI"),
    Feed("Hugging Face Blog", "https://huggingface.co/blog/feed.xml", "en", "AI"),
    Feed("OpenAI News", "https://openai.com/news/rss.xml", "en", "AI"),
    Feed("Google DeepMind", "https://deepmind.google/blog/rss.xml", "en", "AI"),
    Feed("Latent Space", "https://www.latent.space/feed", "en", "AI"),
    # 台灣與其他
    Feed("新頭殼 Newtalk", "https://newtalk.tw/rss/all", "zh", "兩岸"),
    Feed("鏡週刊", "https://www.mirrormedia.mg/rss/news.xml", "zh", "社會與法治"),
    Feed("換日線 Crossing", "https://crossing.cw.com.tw/rss", "zh", "國際"),
    Feed("泛科學", "https://pansci.asia/feed", "zh", "科學與太空"),
    Feed("研之有物", "https://research.sinica.edu.tw/feed/", "zh", "科學與太空"),
    Feed("地球圖輯隊", "https://dq.yam.com/rss.php", "zh", "國際"),
    Feed("Bisnow", "https://www.bisnow.com/rss", "en", "房地產"),
    Feed("Fast Company Work Life", "https://www.fastcompany.com/work-life/rss", "en",
         "職場與勞動"),
    # ── 2026-12-15 第四次擴充 ──
    # 科技社群與產業分析
    Feed("Techmeme", "https://www.techmeme.com/feed.xml", "en", "科技"),
    Feed("Lobsters", "https://lobste.rs/rss", "en", "科技"),
    Feed("LWN.net", "https://lwn.net/headlines/rss", "en", "科技"),
    Feed("Stratechery", "https://stratechery.com/feed/", "en", "科技"),
    # 世界各地區（Middle East Eye 有一定立場）
    Feed("Euronews", "https://www.euronews.com/rss?level=theme&name=news", "en", "國際"),
    Feed("Le Monde English", "https://www.lemonde.fr/en/rss/une.xml", "en", "國際"),
    Feed("Politico Europe", "https://www.politico.eu/feed/", "en", "國際"),
    Feed("Meduza", "https://meduza.io/rss/en/all", "en", "國際"),
    Feed("The Hindu International",
         "https://www.thehindu.com/news/international/feeder/default.rss", "en", "國際"),
    Feed("Middle East Eye", "https://www.middleeasteye.net/rss", "en", "國際"),
    Feed("Rappler", "https://www.rappler.com/feed/", "en", "國際"),
    Feed("紐約時報中文網", "https://cn.nytimes.com/rss/", "zh", "國際"),
    # 科學、健康與經濟
    Feed("Scientific American", "http://rss.sciam.com/ScientificAmerican-Global", "en",
         "科學與太空"),
    Feed("Science News (AAAS)", "https://www.science.org/rss/news_current.xml", "en",
         "科學與太空"),
    Feed("KFF Health News", "https://kffhealthnews.org/feed/", "en", "健康與醫療"),
    Feed("MedPage Today", "https://www.medpagetoday.com/rss/headlines.xml", "en", "健康與醫療"),
    Feed("Liberty Street Economics", "https://libertystreeteconomics.newyorkfed.org/feed/", "en",
         "財經"),
    Feed("Noahpinion", "https://www.noahpinion.blog/feed", "en", "財經"),
]
