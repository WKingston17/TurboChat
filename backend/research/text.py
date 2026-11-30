"""Tokenisation et découpage en phrases, partagés par la recherche et la vérification."""
import re
import unicodedata

_STOP = set(
    """
    a au aux avec ce ces dans de des du elle en et eux il ils je la le les leur lui ma mais me même mes moi mon ne nos notre nous on ou par pas pour qu que qui sa se ses son sur ta te tes toi ton tu un une vos votre vous
    est sont été être avoir ont as ai avait cette cet ça si plus très comme aussi donc car où dont
    the a an and are as at be but by for from has have he her his i in is it its of on or she that their them they this to was we were what when which who will with you your not can do does how why
    """.split()
)

_WORD = re.compile(r"\w+", re.UNICODE)
_SENT_SPLIT = re.compile(r"(?<=[.!?…])\s+(?=[A-ZÀ-ÖØ-Þ0-9«\"(])|\n{2,}|\n(?=\s*[-*•]\s)")


def strip_accents(text: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn"
    )


def normalize(text: str) -> str:
    return strip_accents(text).lower()


def tokens(text: str, keep_stop: bool = False) -> list:
    out = _WORD.findall(normalize(text))
    if keep_stop:
        return out
    return [t for t in out if t not in _STOP and (len(t) > 1 or t.isdigit())]


def stem(token: str) -> str:
    """Racinisation minimale (pluriels, féminins) : suffisant pour apparier 'plantes' et 'plante'."""
    if len(token) > 4 and token.endswith("s"):
        token = token[:-1]
    if len(token) > 5 and token.endswith("x"):
        token = token[:-1]
    return token


def terms(text: str) -> list:
    return [stem(t) for t in tokens(text)]


def split_sentences(text: str) -> list:
    text = text.strip()
    if not text:
        return []
    parts = [p.strip() for p in _SENT_SPLIT.split(text) if p and p.strip()]
    return parts
