"""用人工標註的標題配對校準合併門檻。

tests/fixtures/cluster_pairs.tsv：93 組真實標題配對（在調整門檻前標註 same=1/0）。
tests/fixtures/cluster_corpus.tsv：同一天抓到的全部標題，用來算 IDF（和正式執行時相同規模）。
對每個候選門檻列出精確率（預測同事件中真的是同事件的比例）與召回率。
用法：uv run python tools/eval_cluster.py
"""

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stockdash.news import cluster as C  # noqa: E402

FIX = Path(__file__).resolve().parents[1] / "tests" / "fixtures"


def read(name):
    with open(FIX / name, encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def pair_sims():
    corpus = read("cluster_corpus.tsv")
    idf = {lang: C.idf_table([C.tokens(r["title"], lang) for r in corpus if r["lang"] == lang])
           for lang in ("zh", "en")}
    out = []
    for p in read("cluster_pairs.tsv"):
        a, b = C.tokens(p["title_a"], p["lang"]), C.tokens(p["title_b"], p["lang"])
        out.append((p["lang"], C.similarity(a, b, idf[p["lang"]]), p["same"] == "1"))
    return out


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sims = pair_sims()
    for lang in ("zh", "en"):
        sub = [(s, y) for lg, s, y in sims if lg == lang]
        pos = sum(y for _, y in sub)
        print(f"== {lang}：{len(sub)} 組，其中同事件 {pos} 組（目前門檻 {C.THRESHOLD[lang]}）")
        for thr in (0.12, 0.14, 0.16, 0.18, 0.20, 0.22, 0.25, 0.30, 0.35):
            pred = [(s >= thr, y) for s, y in sub]
            tp = sum(p and y for p, y in pred)
            fp = sum(p and not y for p, y in pred)
            prec = tp / (tp + fp) if tp + fp else float("nan")
            print(f"  門檻 {thr:.2f}：精確率 {prec:.0%}（錯併 {fp}）、召回率 {tp / pos:.0%}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
