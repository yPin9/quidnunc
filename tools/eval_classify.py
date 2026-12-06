"""用標註評估集評估關鍵字分類。

正確 = 預測的主要大類落在人工標註的可接受大類集合中。
同時列出基準：只用來源預設大類（hint）的準確率，用來確認規則真的有幫助。
用法：uv run python tools/eval_classify.py [評估集路徑] [--show-errors]
預設用 tests/fixtures/classify_heldout.tsv（規則定稿後才標註的保留集）。
classify_eval.tsv 是第一版評估集，寫規則時已被看過，只供參考。
"""

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stockdash.news.classify import classify  # noqa: E402

FIX = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
EVAL = FIX / "classify_heldout.tsv"
TARGET = 0.75


def load(path=EVAL):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def evaluate(rows):
    ok = base = 0
    errors = []
    for r in rows:
        labels = set(r["labels"].split("|"))
        cats, _ = classify(r["title"], None, r["hint"], r["source"])
        if cats[0] in labels:
            ok += 1
        else:
            errors.append((r["title"], r["labels"], "|".join(cats)))
        base += r["hint"] in labels
    return ok / len(rows), base / len(rows), errors


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = Path(args[0]) if args else EVAL
    rows = load(path)
    print(f"評估集：{path.name}")
    acc, base, errors = evaluate(rows)
    by_lang = {}
    for lang in ("zh", "en"):
        sub = [r for r in rows if r["lang"] == lang]
        by_lang[lang] = evaluate(sub)[0] if sub else float("nan")
    mixed = [r for r in rows if r["source"] == "Hacker News"]
    if mixed:
        m_acc, m_base, _ = evaluate(mixed)
        print(f"其中 Hacker News（混合型來源）{len(mixed)} 則："
              f"規則 {m_acc:.1%}、只用預設 {m_base:.1%}")
    print(f"評估集 {len(rows)} 則：規則準確率 {acc:.1%}（中文 {by_lang['zh']:.1%}、"
          f"英文 {by_lang['en']:.1%}）；只用來源預設大類 {base:.1%}；目標 {TARGET:.0%}")
    if "--show-errors" in sys.argv:
        for t, want, got in errors:
            print(f"  ✗ {t}\n      標註 {want}  預測 {got}")
    return 0 if acc >= TARGET else 1


if __name__ == "__main__":
    sys.exit(main())
