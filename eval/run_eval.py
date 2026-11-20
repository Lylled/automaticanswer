"""Arviointi: hakutarkkuus (ilmainen, paikallinen) ja koko putki (kutsuu Claude API:a).

    python -m eval.run_eval --retrieval-only           # haku + kynnysarvon kalibrointi
    python -m eval.run_eval --full                     # luokittelu, kiireellisten tunnistus, eskalointi
    python -m eval.run_eval --full --limit 10          # halvempi pikatesti
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from avustaja.config import settings
from avustaja.kb import load_knowledge_base
from avustaja.retrieval import Embedder, VectorRetriever

HERE = Path(__file__).parent


def load_cases(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def eval_retrieval(cases: list[dict], retriever, k: int) -> dict:
    with_src = [c for c in cases if c["sources"]]
    hit1 = hitk = 0
    rr = 0.0
    misses = []
    top_in, top_out = [], []
    for c in cases:
        hits = retriever.search(c["text"], k=10)
        ids = [h.chunk.id for h in hits]
        (top_in if c["sources"] else top_out).append(hits[0].score)
        if not c["sources"]:
            continue
        rank = next((i + 1 for i, cid in enumerate(ids) if cid in c["sources"]), None)
        hit1 += rank == 1
        hitk += rank is not None and rank <= k
        rr += 1 / rank if rank else 0
        if rank != 1:
            misses.append({"id": c["id"], "text": c["text"], "expected": c["sources"],
                           "rank": rank, "got": ids[0], "score": round(hits[0].score, 3)})

    # Kynnysarvo: kuinka moni vastattavissa oleva menisi turhaan ihmiselle ja kuinka
    # moni tietopohjan ulkopuolinen pääsisi luonnosvaiheeseen.
    sweep = []
    for t in [x / 100 for x in range(30, 82, 2)]:
        sweep.append({"threshold": t,
                      "answerable_blocked": sum(s < t for s in top_in) / max(len(top_in), 1),
                      "unanswerable_passed": sum(s >= t for s in top_out) / max(len(top_out), 1)})
    n = len(with_src)
    return {"n": n, f"hit@1": hit1 / n, f"hit@{k}": hitk / n, "mrr": rr / n,
            "misses": misses, "threshold_sweep": sweep}


def eval_full(cases: list[dict], pipeline, workers: int) -> dict:
    def run(c):
        r = pipeline.process(c["text"], "Arviointi")
        return c, r

    with ThreadPoolExecutor(workers) as ex:
        results = list(ex.map(run, cases))

    confusion: dict[str, Counter] = defaultdict(Counter)
    rows = []
    correct = 0
    urgent_tp = urgent_fn = urgent_fp = 0
    esc_correct = 0
    for c, r in results:
        pred = r.classification.category if r.classification else "VIRHE"
        confusion[c["category"]][pred] += 1
        correct += pred == c["category"]
        is_urgent = c["category"] == "kiireellinen"
        urgent_tp += is_urgent and r.urgent
        urgent_fn += is_urgent and not r.urgent
        urgent_fp += (not is_urgent) and r.urgent
        went_human = r.status == "needs_human"
        esc_correct += went_human == c["expect_human"]
        rows.append({"id": c["id"], "text": c["text"], "expected": c["category"], "predicted": pred,
                     "confidence": r.classification.confidence if r.classification else None,
                     "status": r.status, "expect_human": c["expect_human"], "reasons": r.escalation_reasons,
                     "draft": r.draft.reply if r.draft else None,
                     "used_sources": r.draft.used_source_ids if r.draft else []})

    labels = sorted(set(confusion) | {p for row in confusion.values() for p in row})
    per_class = {}
    for lab in labels:
        tp = confusion[lab][lab]
        fp = sum(confusion[o][lab] for o in labels if o != lab)
        fn = sum(confusion[lab].values()) - tp
        per_class[lab] = {"precision": tp / (tp + fp) if tp + fp else 0.0,
                          "recall": tp / (tp + fn) if tp + fn else 0.0, "support": tp + fn}
    n = len(results)
    return {
        "n": n, "accuracy": correct / n,
        "urgent_recall": urgent_tp / max(urgent_tp + urgent_fn, 1),
        "urgent_false_alarms": urgent_fp,
        "escalation_accuracy": esc_correct / n,
        "per_class": per_class,
        "confusion": {k: dict(v) for k, v in confusion.items()},
        "rows": rows,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", type=Path, default=HERE / "kysymykset.jsonl")
    ap.add_argument("--retrieval-only", action="store_true")
    ap.add_argument("--full", action="store_true", help="Ajaa koko putken (maksullisia API-kutsuja)")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--embed-model", default=settings.embed_model)
    args = ap.parse_args()

    cases = load_cases(args.cases)[: args.limit]
    retriever = VectorRetriever(load_knowledge_base(settings.kb_dir), Embedder(args.embed_model),
                                cache_dir=settings.data_dir)
    report: dict = {"at": datetime.now().isoformat(timespec="seconds"), "embed_model": args.embed_model,
                    "llm_model": settings.llm_model, "min_retrieval_score": settings.min_retrieval_score}

    ret = eval_retrieval(cases, retriever, settings.top_k)
    report["retrieval"] = ret
    print(f"\n== Haku ({args.embed_model}), n={ret['n']}")
    print(f"hit@1 {ret['hit@1']:.1%}   hit@{settings.top_k} {ret[f'hit@{settings.top_k}']:.1%}   MRR {ret['mrr']:.3f}")
    print("\nKynnys  vastattavat estetty  ulkopuoliset läpi")
    for s in ret["threshold_sweep"]:
        mark = "  <- nykyinen" if abs(s["threshold"] - settings.min_retrieval_score) < 1e-9 else ""
        print(f"{s['threshold']:.2f}   {s['answerable_blocked']:>8.0%}   {s['unanswerable_passed']:>12.0%}{mark}")
    if ret["misses"]:
        print("\nHuti ensimmäisellä sijalla:")
        for m in ret["misses"]:
            print(f"  #{m['id']} sija={m['rank']} sai={m['got']} ({m['score']})  {m['text'][:60]}")

    if args.full:
        from avustaja.llm import AssistantLLM
        from avustaja.pipeline import Pipeline
        full = eval_full(cases, Pipeline(settings, AssistantLLM(settings), retriever), args.workers)
        report["full"] = full
        print(f"\n== Koko putki ({settings.llm_model}), n={full['n']}")
        print(f"Luokittelun tarkkuus {full['accuracy']:.1%}")
        print(f"Kiireellisten tunnistus (recall) {full['urgent_recall']:.1%}, vääriä hälytyksiä {full['urgent_false_alarms']}")
        print(f"Oikea päätös ihmiselle / luonnokseen {full['escalation_accuracy']:.1%}")
        print("\nLuokka                precision  recall  n")
        for lab, m in full["per_class"].items():
            print(f"{lab:<22}{m['precision']:>8.0%}{m['recall']:>8.0%}  {m['support']}")
        wrong = [r for r in full["rows"] if r["expected"] != r["predicted"] or (r["status"] == "needs_human") != r["expect_human"]]
        if wrong:
            print("\nPoikkeamat:")
            for r in wrong:
                print(f"  #{r['id']} odotettu={r['expected']} sai={r['predicted']} tila={r['status']} | {r['text'][:50]}")
    elif not args.retrieval_only:
        print("\n(Luokittelua ei ajettu. Lisää --full, kun ANTHROPIC_API_KEY on asetettu.)")

    out = HERE / "tulokset" / f"{datetime.now():%Y%m%d-%H%M%S}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nTulokset: {out}")


if __name__ == "__main__":
    main()
