from stockdash.news.classify import OTHER, classify


def test_keyword_beats_hint_when_strong():
    cats, topics = classify("共軍軍機擾台 國軍嚴密監控", hint="財經")
    assert cats[0] == "國防"
    assert "國防›台海與共軍" in topics


def test_hint_breaks_ties_and_is_fallback():
    assert classify("某地舉辦活動", hint="國際")[0] == ["國際"]
    assert classify("Nothing matches here", hint=None)[0] == [OTHER]


def test_multi_label_capped():
    cats, _ = classify("台積電美國擴廠 川普關稅 共軍無人機 太空衛星", hint="財經")
    assert 1 < len(cats) <= 3 and cats[0] == "財經"


def test_english_acronym_needs_word_boundary():
    # "said" 不能命中 AI；"AI" 要命中
    assert classify("He said nothing", hint=None)[0] == [OTHER]
    assert classify("New AI model released", hint=None)[0][0] == "AI"  # 5bo.15 起 AI 獨立成大類


def test_description_counts_less_than_title():
    cats, _ = classify("Bitcoin falls again", "The Pentagon said nothing", hint=None)
    assert cats[0] == "加密貨幣"  # 5bo.15 起加密貨幣獨立成大類


def test_hacker_news_topic():
    _, topics = classify("Show HN: a tiny Rust compiler", hint="科技", source="Hacker News")
    assert "科技›Hacker News" in topics
