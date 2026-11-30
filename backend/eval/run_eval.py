"""
Evaluation harness for TurboChat.

    python -m eval.run_eval            # from backend/ ; prints Markdown tables
    python -m eval.run_eval --json out.json

Measures, on a small fixed corpus (eval/corpus):
  1. retrieval: hit@k and MRR, with ablations (BM25 only, hybrid, hybrid + rerank);
  2. answers from the configured provider (extractive by default, no model): answers
     containing the expected information, abstention on unanswerable questions,
     citation faithfulness;
  3. the verifier itself, on hand-labelled sentences.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from research.embeddings import make_embedder  # noqa: E402
from research.engine import Engine  # noqa: E402
from research.llm import make_provider  # noqa: E402
from research.store import Store  # noqa: E402
from research.verify import check_answer  # noqa: E402


def build_engine(env=os.environ):
    engine = Engine(Store(":memory:"), make_embedder(env), make_provider(env))
    corpus = os.path.join(HERE, "corpus")
    for name in sorted(os.listdir(corpus)):
        with open(os.path.join(corpus, name), "rb") as f:
            engine.ingest_bytes(name, f.read())
    return engine


def evidence_rank(engine, item, k, **mode):
    hits = engine.retriever.search(item["q"], k=k, **mode)
    for rank, h in enumerate(hits, start=1):
        if h.chunk.doc_name == item["doc"] and item["evidence"] in h.chunk.text:
            return rank
    return None


def retrieval_report(engine, items):
    modes = {
        "BM25 only": dict(hybrid=False, rerank=False),
        "BM25 + vectors (RRF)": dict(hybrid=True, rerank=False),
        "BM25 + vectors + rerank": dict(hybrid=True, rerank=True),
    }
    out = {}
    for label, mode in modes.items():
        ranks = [evidence_rank(engine, it, 10, **mode) for it in items]
        n = len(ranks)
        out[label] = {
            "hit@1": sum(r == 1 for r in ranks) / n,
            "hit@3": sum(r is not None and r <= 3 for r in ranks) / n,
            "hit@5": sum(r is not None and r <= 5 for r in ranks) / n,
            "mrr": sum(1 / r for r in ranks if r) / n,
        }
    return out


def answer_report(engine, data):
    ok = cited_ok = sent_total = sent_supported = quotes = quotes_verbatim = 0
    for it in data["answerable"]:
        res = engine.ask(it["q"], k=5)
        if it["answer_contains"].lower() in res["answer"].lower():
            ok += 1
        for s in res["sentences"]:
            if s["status"] != "abstention":
                sent_total += 1
                sent_supported += s["status"].startswith("supported")
        for c in res["citations"]:
            quotes += 1
            passage = next(p for p in res["passages"] if p["n"] == c["n"])
            quotes_verbatim += c["quote"] in passage["text"]
    abstained = sum(engine.ask(q, k=5)["verification"]["abstained"] for q in data["unanswerable"])
    n = len(data["answerable"])
    return {
        "answers_with_expected_info": ok / n,
        "sentences_supported": sent_supported / sent_total if sent_total else None,
        "quotes_verbatim": quotes_verbatim / quotes if quotes else None,
        "abstain_on_unanswerable": abstained / len(data["unanswerable"]),
    }


def verifier_report():
    with open(os.path.join(HERE, "verifier_cases.json"), encoding="utf-8") as f:
        data = json.load(f)
    tp = fp = fn = tn = 0
    misses = []
    for case in data["cases"]:
        res = check_answer(case["s"], data["passages"])
        flagged = any(r["status"] == "unsupported" for r in res)
        truth_bad = not case["supported"]
        if flagged and truth_bad:
            tp += 1
        elif flagged and not truth_bad:
            fp += 1
            misses.append(("false positive", case["s"]))
        elif not flagged and truth_bad:
            fn += 1
            misses.append(("missed", case["s"]))
        else:
            tn += 1
    return {
        "cases": len(data["cases"]),
        "unsupported_precision": tp / (tp + fp) if tp + fp else None,
        "unsupported_recall": tp / (tp + fn) if tp + fn else None,
        "misses": misses,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json")
    args = ap.parse_args()
    engine = build_engine()
    with open(os.path.join(HERE, "questions.json"), encoding="utf-8") as f:
        data = json.load(f)
    result = {
        "config": {"provider": engine.provider.name, "embedder": engine.embedder.name,
                   "documents": len(engine.store.documents()), "answerable": len(data["answerable"]),
                   "unanswerable": len(data["unanswerable"])},
        "retrieval": retrieval_report(engine, data["answerable"]),
        "answers": answer_report(engine, data),
        "verifier": verifier_report(),
    }
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
    c = result["config"]
    print(f"Provider: {c['provider']} | embeddings: {c['embedder']} | {c['documents']} documents, "
          f"{c['answerable']} questions + {c['unanswerable']} unanswerable\n")
    print("| Retrieval | hit@1 | hit@3 | hit@5 | MRR |\n|---|---|---|---|---|")
    for label, m in result["retrieval"].items():
        print(f"| {label} | {m['hit@1']:.2f} | {m['hit@3']:.2f} | {m['hit@5']:.2f} | {m['mrr']:.2f} |")
    a = result["answers"]
    print(f"\nAnswers containing the expected information: {a['answers_with_expected_info']:.2f}")
    print(f"Answer sentences judged supported: {a['sentences_supported']:.2f}")
    print(f"Citations whose quote is verbatim: {a['quotes_verbatim']:.2f}")
    print(f"Abstention on unanswerable questions: {a['abstain_on_unanswerable']:.2f}")
    v = result["verifier"]
    print(f"\nVerifier ({v['cases']} labelled sentences): precision {v['unsupported_precision']:.2f}, recall {v['unsupported_recall']:.2f}")
    for kind, s in v["misses"]:
        print(f"  - {kind} : {s}")


if __name__ == "__main__":
    main()
