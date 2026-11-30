"""
Vérification d'une réponse : chaque phrase est comparée aux passages récupérés.

Principe : une phrase est 'supported' si ses termes de contenu (et tous ses
nombres) se retrouvent dans les passages qu'elle cite (ou, à défaut, dans
l'ensemble des passages). C'est un contrôle lexical : il attrape les ajouts,
les chiffres inventés et les citations erronées, pas les contresens qui
réutilisent les mêmes mots (négation, inversion de relation).
"""
import re
from typing import List

from .llm import ABSTAIN
from .text import normalize, split_sentences, terms, tokens

SUPPORT_THRESHOLD = 0.6
MIN_CONTENT_TERMS = 2
_CITE = re.compile(r"\[(\d+)\]")
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


_WORD_NUMBERS = {
    "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10",
    "un": "1", "une": "1", "deux": "2", "trois": "3", "quatre": "4", "cinq": "5", "six_": "6", "sept": "7", "huit": "8", "neuf": "9", "dix": "10",
}
_NEGATION = {"not", "no", "never", "none", "without", "cannot", "ne", "pas", "jamais", "aucun", "aucune", "sans", "nest", "isnt", "dont", "doesnt"}


def _numbers(text: str) -> set:
    found = {n.replace(",", ".") for n in _NUMBER.findall(text)}
    for w in tokens(text, keep_stop=True):
        if w in _WORD_NUMBERS and w not in ("un", "une"):  # "un/une" sont des articles
            found.add(_WORD_NUMBERS[w])
    return found


def _negated(text: str) -> bool:
    flat = normalize(text).replace("'", " ").replace("n't", "nt")
    return any(w in _NEGATION for w in re.findall(r"\w+", flat))


def check_answer(answer: str, passages: List[dict], threshold: float = SUPPORT_THRESHOLD) -> List[dict]:
    by_n = {p["n"]: p for p in passages}
    results = []
    # "Phrase. [1]" devient "Phrase [1]." pour que la citation reste avec sa phrase
    answer = re.sub(r"([.!?…])((?:\s*\[\d+\])+)", r"\2\1", answer.strip())
    for sentence in split_sentences(answer):
        cited = [int(n) for n in _CITE.findall(sentence)]
        clean = _CITE.sub("", sentence).strip()
        entry = {"text": sentence, "citations": cited, "status": "", "coverage": None, "quote": None, "reason": ""}
        if clean.rstrip(".") == ABSTAIN.rstrip("."):
            entry.update(status="abstention", reason="Le système indique ne pas avoir de réponse.")
            results.append(entry)
            continue
        invalid = [n for n in cited if n not in by_n]
        content = list(dict.fromkeys(terms(clean)))
        if invalid:
            entry.update(status="unsupported", reason=f"Citation inexistante : {invalid}")
        elif len(content) < MIN_CONTENT_TERMS:
            entry.update(status="uncheckable", reason="Trop peu de contenu pour être vérifiée.")
        else:
            pool = [by_n[n] for n in cited] if cited else passages
            pool_terms = set()
            pool_nums = set()
            for p in pool:
                pool_terms.update(terms(p["text"]))
                pool_nums.update(_numbers(p["text"]))
            coverage = sum(t in pool_terms for t in content) / len(content)
            missing_nums = _numbers(clean) - pool_nums
            entry["coverage"] = round(coverage, 2)
            if missing_nums:
                entry.update(status="unsupported", reason=f"Nombre absent des passages : {sorted(missing_nums)}")
            elif coverage < threshold:
                missing = [t for t in content if t not in pool_terms][:6]
                entry.update(status="unsupported", reason=f"Termes absents des passages : {missing}")
            else:
                quote = best_quote(clean, pool)
                if quote and _negated(clean) != _negated(quote["text"]):
                    entry.update(status="unsupported", reason="La phrase et sa source ne s'accordent pas sur la négation.")
                else:
                    entry["status"] = "supported" if cited else "supported_uncited"
                    entry["reason"] = "" if cited else "Phrase sans citation, retrouvée dans les passages."
                    entry["quote"] = quote
        results.append(entry)
    return results


def best_quote(sentence: str, passages: List[dict]):
    """La phrase de source qui recouvre le mieux la phrase de réponse, copiée telle quelle."""
    target = set(terms(sentence))
    best, best_score = None, 0.0
    for p in passages:
        for s in split_sentences(p["text"]):
            st = set(terms(s))
            if not st:
                continue
            score = len(target & st) / len(target) if target else 0
            if score > best_score:
                best, best_score = {"n": p["n"], "text": s.strip()}, score
    return best


def summarize(checks: List[dict]) -> dict:
    countable = [c for c in checks if c["status"] in ("supported", "supported_uncited", "unsupported")]
    bad = [c for c in countable if c["status"] == "unsupported"]
    return {
        "sentences": len(checks),
        "checked": len(countable),
        "unsupported": len(bad),
        "all_supported": bool(countable) and not bad,
        "abstained": any(c["status"] == "abstention" for c in checks),
    }
