"""關鍵字分類：19 大類 › 主題。不使用 AI。

規則：
- 中文關鍵字以子字串比對；英文關鍵字比對前後不是英文字母（避免 AI 命中 said）。
  全大寫縮寫（AI、EV、PLA…）區分大小寫，其餘不分。
- 每個大類的分數 = 標題命中的不同關鍵字數 ×2 + 描述命中數 ×1 + 來源預設大類 1 分
  （地名類主題的命中只算 0.5，見 GEO_TOPICS）。
- 分數最高的是主要大類（同分時來源預設大類優先）；其他有關鍵字命中、
  分數達最高分一半的大類也列入，最多 3 個。
- 完全沒有關鍵字命中時，用來源預設大類；沒有預設大類則為「其他」。
"""

import re
from functools import lru_cache

TAXONOMY: dict[str, dict[str, list[str]]] = {
    "財經": {
        "台股": ["台股", "加權指數", "上市櫃", "營收", "法說", "除息", "證交所", "櫃買", "外資",
               "投信", "漲停", "跌停", "台指"],
        "美股": ["美股", "道瓊", "那斯達克", "標普", "S&P 500", "Nasdaq", "Dow Jones",
               "Wall Street", "stocks", "shares", "earnings", "IPO"],
        "總經與央行": ["央行", "升息", "降息", "利率", "通膨", "CPI", "GDP", "聯準會", "Fed",
                  "關稅", "匯率", "新台幣", "出口", "inflation", "interest rate", "central bank",
                  "recession", "tariff", "tariffs", "economy", "economic", "unemployment",
                  "jobs report"],
        "半導體產業": ["台積電", "半導體", "晶圓", "TSMC", "semiconductor", "chipmaker"],
        "企業與市場": ["收購", "併購", "財報", "獲利", "股價", "投資人", "稅",
                  "merger", "acquisition", "revenue", "profit", "investors",
                  "valuation", "shareholders"],
    },
    "科技": {
        "軟體與開源": ["軟體", "開源", "Linux", "Windows", "微軟", "Microsoft", "Google", "Apple",
                  "蘋果", "software", "open source", "GitHub", "programming", "developer",
                  "developers", "雲端", "cloud", "AWS", "資料中心", "data center", "Rust",
                  "Python", "app", "apps"],
        "資安": ["資安", "駭客", "漏洞", "勒索", "惡意程式", "hacker", "hackers", "hack",
               "vulnerability", "ransomware", "malware", "breach", "cybersecurity", "exploit",
               "OpenSSH", "phishing"],
        "消費電子與網路": ["iPhone", "手機", "smartphone", "筆電", "laptop", "gadget", "TikTok",
                    "social media", "社群", "Meta", "YouTube"],
        "晶片與硬體": ["晶片", "chip", "chips", "CPU", "GPU", "半導體", "semiconductor", "伺服器",
                  "server", "servers", "輝達", "Nvidia", "Intel", "AMD"],
    },
    "國防": {
        "台海與共軍": ["共軍", "解放軍", "軍機", "擾台", "國軍", "台海", "PLA", "軍演", "共機"],
        "軍售與採購": ["軍售", "arms sale", "軍購", "F-16", "海馬士", "HIMARS", "Patriot", "愛國者",
                  "procurement"],
        "武器與無人機": ["無人機", "drone", "drones", "飛彈", "missile", "missiles", "潛艦",
                   "submarine", "stealth", "匿蹤", "戰機", "fighter jet", "hypersonic", "武器",
                   "weapon", "weapons", "攔截"],
        "俄烏戰爭": ["烏克蘭", "俄羅斯", "俄軍", "烏軍", "Ukraine", "Ukrainian", "Russia",
                 "Russian", "Kremlin", "普丁", "普廷", "Putin", "Zelensky", "澤倫斯基"],
        "國防政策": ["國防", "國防部", "國防預算", "defense", "defence", "military", "Pentagon",
                 "五角大廈", "Navy", "Army", "Air Force", "海軍", "陸軍", "空軍", "NATO", "北約",
                 "兵役", "軍事", "troops", "美軍"],
    },
    "國際": {
        "美國": ["川普", "Trump", "白宮", "White House", "Congress", "國會", "民主黨", "共和黨",
               "Senate", "參議院", "美國", "Washington"],
        "中國": ["中國", "北京", "習近平", "China", "Chinese", "Beijing", "Xi Jinping"],
        "歐洲": ["歐盟", "EU", "英國", "法國", "德國", "Europe", "European", "UK", "Britain",
               "British", "France", "French", "Germany", "German"],
        "日韓": ["日本", "南韓", "韓國", "北韓", "Japan", "Japanese", "South Korea", "North Korea",
               "首相", "Tokyo", "Seoul"],
        "中東": ["以色列", "加薩", "伊朗", "Israel", "Israeli", "Gaza", "Iran", "Iranian", "Syria",
               "敘利亞", "黎巴嫩", "Lebanon", "Saudi", "Hezbollah", "Houthi", "中東"],
        "其他地區": ["委內瑞拉", "Venezuela", "Venezuelan", "印尼", "Indonesia", "India", "印度",
                 "Africa", "African", "非洲", "巴西", "Brazil", "Mexico", "墨西哥"],
        "外交與國際組織": ["聯合國", "UN", "United Nations", "外交", "峰會", "summit", "制裁",
                     "sanctions", "外長", "diplomat", "大使", "談判"],
    },
    "兩岸": {
        "兩岸關係": ["兩岸", "陸委會", "統戰", "中共", "海基會", "cross-strait", "對岸", "陸方"],
        "台灣政治": ["立法院", "立院", "行政院", "賴總統", "賴清德", "國民黨",
                 "民進黨", "民眾黨", "總統府", "罷免", "縣市長", "議員", "Legislative Yuan",
                 "KMT", "DPP", "Taiwanese", "Taiwan", "Taipei"],
        "台灣社會": ["台灣", "臺灣", "國人"],
    },
    "能源與氣候": {
        "油價與燃料": ["油價", "原油", "石油", "中油", "OPEC", "oil", "crude", "Brent", "gasoline",
                  "汽油", "柴油", "天然氣", "LNG", "natural gas", "能源"],
        "電力與核能": ["電力", "電價", "核能", "核電", "台電", "停電", "電網", "power grid",
                  "nuclear power", "electricity", "reactor", "grid"],
        "綠能與儲能": ["綠能", "太陽能", "風電", "儲能", "充電", "solar", "wind power",
                  "battery", "renewable", "charging", "kWh"],
        "氣候與天氣": ["氣候", "暖化", "淨零", "碳排", "排放", "climate", "carbon", "emissions",
                  "warming", "flood", "flooding", "洪水", "熱浪", "heatwave", "氣溫",
                  "颱風", "乾旱", "drought"],
    },
    "科學與太空": {
        "太空": ["太空", "衛星", "火箭", "登月", "月球", "火星", "NASA", "SpaceX", "星艦",
               "Starship", "rocket", "satellite", "satellites", "launch", "moon", "lunar",
               "Mars", "orbit", "astronaut", "太空人", "銀河", "galaxy", "exoplanet", "telescope",
               "望遠鏡", "space", "天文"],
        "科學研究": ["科學家", "研究團隊", "物理", "化學", "生物", "基因", "演化", "scientists",
                 "researchers", "physics", "quantum", "量子", "biology", "gene", "DNA", "fossil",
                 "化石", "species", "wildlife", "chemistry"],
    },
    # ── 2026-12-07 新增（5bo.11）。原「科學與太空›醫療與健康」併入「健康與醫療」。──
    "健康與醫療": {
        "疾病與治療": ["癌", "腫瘤", "中風", "失智", "糖尿病", "高血壓", "心臟病", "慢性病",
                  "病患", "病人", "罹患", "症狀", "治療", "手術", "醫師", "醫生", "醫院",
                  "醫療", "醫學", "臨床", "cancer", "tumor", "stroke", "dementia", "diabetes",
                  "patients", "patient", "symptoms", "treatment", "surgery", "doctors",
                  "hospital", "hospitals", "clinical", "disease", "illness", "NHS"],
        "傳染病與公衛": ["疫苗", "病毒", "感染", "流感", "新冠", "登革熱", "腸病毒", "疫情",
                    "確診", "疾管署", "衛福部", "公衛", "食安", "vaccine", "vaccines", "virus",
                    "infection", "flu", "COVID", "outbreak", "CDC", "WHO", "public health"],
        "藥物與生技": ["新藥", "藥物", "藥廠", "製藥", "生技", "健保", "FDA", "drug", "drugs",
                  "pharma", "biotech", "medicine", "medication"],
        "身心保健": ["健康", "飲食", "減肥", "營養", "熱量", "睡眠", "保健", "長照", "心理健康",
                 "憂鬱", "焦慮", "health", "diet", "nutrition", "obesity", "sleep",
                 "mental health", "depression", "anxiety"],
    },
    "社會與法治": {
        "司法與犯罪": ["法院", "地院", "高院", "判決", "判刑", "起訴", "羈押", "地檢署",
                  "檢察官", "檢方", "警方", "警察", "逮捕", "嫌犯", "殺人", "詐騙", "詐團",
                  "毒品", "性侵", "竊盜", "酒駕", "court", "judge", "sentenced", "prosecutors",
                  "police", "arrested", "murder", "fraud", "scam", "lawsuit", "convicted",
                  "jury", "crime"],
        "事故與災害": ["車禍", "火災", "火警", "墜樓", "溺水", "意外", "地震", "豪雨", "淹水",
                  "消防", "救災", "crash", "accident", "earthquake", "flood", "flooding",
                  "rescue", "wildfire"],
        "社福與人口": ["民眾", "居民", "社區", "社福", "少子化", "高齡", "長者", "人口",
                  "homeless", "residents", "welfare"],
    },
    "運動": {
        "棒球": ["棒球", "中職", "職棒", "大聯盟", "MLB", "投手", "打者", "全壘打", "少棒",
               "經典賽", "baseball", "pitcher", "Yankees", "Dodgers"],
        "籃球": ["籃球", "NBA", "PLG", "TPBL", "灌籃", "basketball", "Lakers", "Celtics"],
        "足球": ["足球", "世足", "世界盃", "英超", "西甲", "歐冠", "soccer", "Premier League",
               "Champions League", "FIFA"],
        "其他賽事": ["奧運", "亞運", "網球", "高爾夫", "羽球", "桌球", "田徑", "馬拉松", "射箭",
                 "選手", "金牌", "銀牌", "銅牌", "賽事", "聯賽", "球隊", "球員", "Olympics",
                 "tennis", "golf", "F1", "Grand Prix", "NFL", "NHL", "athlete", "athletes",
                 "tournament", "rugby", "cricket", "boxing", "UFC"],
    },
    "娛樂與文化": {
        "影視": ["電影", "影展", "金馬", "金鐘", "奧斯卡", "票房", "影集", "日劇", "韓劇", "導演",
               "演員", "主演", "Netflix", "迪士尼", "film", "films", "movie", "movies",
               "box office", "Oscars", "Emmy", "actor", "actress", "Hollywood", "HBO", "TV"],
        "音樂與明星": ["歌手", "演唱會", "專輯", "樂團", "偶像", "藝人", "金曲", "singer",
                  "concert", "concerts", "album", "band", "Grammy", "celebrity", "K-pop"],
        "藝文": ["藝術", "展覽", "美術館", "博物館", "文化部", "古蹟", "文學", "小說", "作家",
               "新書", "出版", "戲劇", "舞蹈", "art", "museum", "exhibition", "novel",
               "author", "books", "theatre", "theater", "gallery", "heritage"],
    },
    # ── 2026-12-07 新增 8 類（5bo.15）。AI 自科技、加密貨幣自財經、遊戲與動漫自娛樂與文化、
    #    教育與勞動、交通自社會與法治、電動車自能源與氣候移出。──
    "AI": {
        "模型與研發": ["OpenAI", "Anthropic", "Claude", "Gemini", "LLM", "LLMs", "大型語言模型",
                  "大模型", "machine learning", "機器學習", "深度學習", "deep learning", "AGI",
                  "DeepSeek", "Mistral", "Llama", "GPT", "Grok", "xAI", "算力", "神經網路",
                  "neural network", "AI model", "AI models", "AI模型", "AI 模型"],
        "AI 應用與影響": ["AI", "人工智慧", "artificial intelligence", "ChatGPT", "生成式",
                     "generative", "AI agent", "AI agents", "agentic", "聊天機器人", "chatbot",
                     "chatbots", "Copilot", "deepfake", "deepfakes", "深偽"],
    },
    "加密貨幣": {
        "幣價與市場": ["比特幣", "以太幣", "以太坊", "加密貨幣", "虛擬貨幣", "虛擬資產", "幣價",
                  "幣圈", "狗狗幣", "Bitcoin", "BTC", "Ethereum", "ETH", "crypto",
                  "cryptocurrency", "cryptocurrencies", "altcoin", "altcoins", "Solana", "XRP",
                  "Dogecoin", "memecoin", "memecoins"],
        "交易所與區塊鏈": ["幣安", "Binance", "Coinbase", "Kraken", "OKX", "穩定幣", "stablecoin",
                     "stablecoins", "USDT", "Tether", "DeFi", "NFT", "NFTs", "區塊鏈",
                     "blockchain", "Web3", "on-chain", "鏈上"],
    },
    "房地產": {
        "房市與房價": ["房市", "房價", "房地產", "不動產", "建案", "預售屋", "新成屋", "中古屋",
                  "豪宅", "實價登錄", "買房", "購屋", "建商", "房仲", "housing market",
                  "home prices", "house prices", "real estate", "property market", "homebuyers",
                  "homebuilder", "homebuilders", "Realtor", "Realtors", "home sales"],
        "房貸與租屋": ["打房", "房貸", "囤房稅", "房地合一", "社宅", "社會住宅", "租金", "租屋",
                  "房東", "房客", "mortgage", "mortgages", "rent", "renters", "landlord",
                  "landlords", "tenants", "affordable housing", "housing"],
    },
    "交通與汽車": {
        "汽車與電動車": ["汽車", "車廠", "新車", "車款", "電動車", "油電", "休旅車", "車市",
                    "豐田", "特斯拉", "比亞迪", "福斯", "自駕", "Tesla", "EV", "EVs",
                    "electric vehicle", "electric vehicles", "automaker", "automakers", "car",
                    "cars", "SUV", "Toyota", "BYD", "Volkswagen", "self-driving", "robotaxi",
                    "Waymo"],
        "大眾運輸": ["交通部", "捷運", "台鐵", "高鐵", "公車", "客運", "鐵路", "地鐵", "火車",
                 "transit", "railway", "rail", "train", "trains", "subway"],
        "航空": ["航空", "航班", "班機", "機場", "長榮航", "華航", "星宇", "airline", "airlines",
               "airport", "airports", "flight", "flights", "Boeing", "Airbus", "FAA",
               "aviation"],
        "道路交通": ["國道", "塞車", "交通", "道路", "駕駛", "機車", "行人", "駕照", "traffic",
                 "highway", "drivers", "road safety"],
    },
    "教育": {
        "學校與升學": ["學生", "學校", "校園", "老師", "教師", "學測", "會考", "分科", "升學",
                  "招生", "國中", "高中", "國小", "幼兒園", "補習", "課綱", "students", "student",
                  "school", "schools", "teachers", "teacher", "classroom", "pupils", "exam",
                  "exams"],
        "高等教育": ["大學", "教授", "研究所", "博士", "留學", "學位", "university",
                 "universities", "college", "colleges", "campus", "professor", "tuition",
                 "graduates"],
        "教育政策": ["教育部", "教育", "教改", "雙語", "師資", "學貸", "education", "curriculum",
                 "student loans", "Department of Education"],
    },
    "職場與勞動": {
        "薪資與就業": ["薪資", "加薪", "減薪", "年終", "最低工資", "基本工資", "失業", "就業",
                  "求職", "職缺", "招募", "薪水", "wages", "wage", "salary", "salaries",
                  "hiring", "jobs", "employment", "job market", "minimum wage"],
        "勞動權益": ["勞工", "勞動部", "勞基法", "工時", "加班", "過勞", "罷工", "工會", "職災",
                 "移工", "資遣", "裁員", "無薪假", "workers", "worker", "labor", "labour",
                 "union", "unions", "strike", "strikes", "layoffs", "laid off", "overtime"],
        "職場": ["職場", "主管", "上班族", "員工", "遠距", "面試", "履歷", "離職", "人資",
               "employees", "employee", "workplace", "remote work", "hybrid work",
               "return to office", "career", "careers", "HR", "burnout"],
    },
    "生活與消費": {
        "美食與餐飲": ["美食", "餐廳", "小吃", "料理", "甜點", "咖啡", "手搖飲", "米其林", "夜市",
                  "食譜", "restaurant", "restaurants", "recipe", "recipes", "food", "chef",
                  "Michelin", "coffee", "cooking"],
        "旅遊": ["旅遊", "旅行", "觀光", "景點", "飯店", "旅館", "民宿", "出國", "自由行",
               "travel", "tourism", "tourist", "tourists", "hotel", "hotels", "vacation",
               "resort", "cruise"],
        "購物與物價": ["物價", "漲價", "百貨", "超商", "量販", "優惠", "折扣", "週年慶", "電商",
                  "購物", "消費者", "消基會", "外送", "prices", "shopping", "retail",
                  "retailer", "retailers", "consumers", "discount", "deals", "grocery",
                  "Black Friday"],
    },
    "遊戲與動漫": {
        "電玩": ["電玩", "遊戲", "手遊", "電競", "玩家", "任天堂", "Nintendo", "Switch 2",
               "PlayStation", "PS5", "Xbox", "Steam", "video game", "video games", "gaming",
               "gamer", "gamers", "esports"],
        "動漫": ["動畫", "漫畫", "動漫", "輕小說", "聲優", "新番", "cosplay", "anime", "manga",
               "Crunchyroll", "吉卜力", "Ghibli", "寶可夢", "Pokémon", "Pokemon"],
        "遊戲產業": ["Ubisoft", "Square Enix", "Capcom", "Bandai Namco", "Epic Games", "Valve",
                 "Take-Two", "Grand Theft Auto", "GTA", "Roblox", "Minecraft", "Fortnite",
                 "Activision", "Blizzard"],
    },
}

OTHER = "其他"
# 地名類主題幾乎出現在各種新聞（例如「中國車廠」「EU 法規」），命中權重減半，
# 避免把財經、科技、能源新聞都拉進國際。
GEO_TOPICS = {("國際", "美國"), ("國際", "中國"), ("國際", "歐洲"), ("國際", "日韓"),
              ("國際", "其他地區"), ("兩岸", "台灣社會")}
MAX_CATS = 3


def _pattern(kw: str) -> re.Pattern:
    if re.search(r"[A-Za-z]", kw):
        flags = 0 if (kw.isupper() and len(kw) <= 5) else re.IGNORECASE
        return re.compile(rf"(?<![A-Za-z]){re.escape(kw)}(?![A-Za-z])", flags)
    return re.compile(re.escape(kw))


@lru_cache(maxsize=1)
def _compiled():
    return {
        cat: {topic: [(kw, _pattern(kw)) for kw in kws] for topic, kws in topics.items()}
        for cat, topics in TAXONOMY.items()
    }


def _hits(text: str) -> dict[str, dict[str, set[str]]]:
    out: dict[str, dict[str, set[str]]] = {}
    if not text:
        return out
    for cat, topics in _compiled().items():
        for topic, pats in topics.items():
            found = {kw for kw, p in pats if p.search(text)}
            if found:
                out.setdefault(cat, {})[topic] = found
    return out


def classify(title: str, description: str | None = None, hint: str | None = None,
             source: str | None = None) -> tuple[list[str], list[str]]:
    """回傳 (大類清單，主要大類在前；主題清單，格式「大類›主題」)。"""
    th, dh = _hits(title), _hits(description or "")
    scores: dict[str, float] = {}
    def weighted(hits: dict[str, dict[str, set[str]]], cat: str) -> float:
        seen: set[str] = set()
        total = 0.0
        for topic, kws in hits.get(cat, {}).items():
            new = kws - seen
            seen |= kws
            total += len(new) * (0.5 if (cat, topic) in GEO_TOPICS else 1.0)
        return total

    for cat in TAXONOMY:
        s = 2 * weighted(th, cat) + weighted(dh, cat)
        if s:
            scores[cat] = s
    keyword_cats = set(scores)
    if hint in TAXONOMY:
        scores[hint] = scores.get(hint, 0) + 1
    if not keyword_cats:
        cats = [hint] if hint in TAXONOMY else [OTHER]
    else:
        ranked = sorted(scores, key=lambda c: (-scores[c], c != hint))
        top = scores[ranked[0]]
        cats = [ranked[0]] + [
            c for c in ranked[1:] if c in keyword_cats and scores[c] >= top / 2
        ]
        cats = cats[:MAX_CATS]
    topics = []
    for cat in cats:
        for topic in {**dh.get(cat, {}), **th.get(cat, {})}:
            topics.append(f"{cat}›{topic}")
    if source == "Hacker News" and "科技" in cats:
        topics.append("科技›Hacker News")
    return cats, topics
