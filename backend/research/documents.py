"""Lecture des documents (PDF, Markdown, texte, HTML) et découpage qui respecte la structure."""
import re
from dataclasses import dataclass
from typing import List, Optional

from .text import split_sentences

TARGET_CHARS = 900
MAX_CHARS = 1400
OVERLAP_SENTENCES = 1


@dataclass
class Block:
    """Un paragraphe de texte avec son contexte d'origine."""
    text: str
    page: Optional[int] = None
    heading: str = ""


@dataclass
class Chunk:
    text: str
    page: Optional[int]
    heading: str


def _paragraphs(text: str) -> List[str]:
    text = text.replace("\r\n", "\n")
    # Un PDF coupe les lignes en milieu de phrase : on recolle les retours simples
    text = re.sub(r"(?<![.!?:;\n])\n(?!\n|\s*[-*•#\d])", " ", text)
    return [re.sub(r"[ \t]+", " ", p).strip() for p in re.split(r"\n\s*\n", text) if p.strip()]


def parse_pdf(data: bytes) -> List[Block]:
    import io

    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    blocks = []
    for number, page in enumerate(reader.pages, start=1):
        for para in _paragraphs(page.extract_text() or ""):
            blocks.append(Block(text=para, page=number))
    return blocks


def parse_markdown(text: str) -> List[Block]:
    blocks, path = [], []
    in_code = False
    buffer: List[str] = []

    def flush():
        if buffer:
            body = "\n".join(buffer).strip()
            if body:
                for para in _paragraphs(body):
                    blocks.append(Block(text=para, heading=" > ".join(path)))
            buffer.clear()

    for line in text.replace("\r\n", "\n").split("\n"):
        if line.strip().startswith("```"):
            in_code = not in_code
            buffer.append(line)
            continue
        m = None if in_code else re.match(r"^(#{1,6})\s+(.*?)\s*#*$", line)
        if m:
            flush()
            level = len(m.group(1))
            del path[level - 1:]
            path.append(m.group(2).strip())
        else:
            buffer.append(line)
    flush()
    return blocks


def parse_text(text: str) -> List[Block]:
    return [Block(text=p) for p in _paragraphs(text)]


def parse_html(html: str):
    """Renvoie (titre, blocs) en gardant la hiérarchie des titres h1-h6."""
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "noscript", "nav", "footer", "header", "form", "aside", "svg"]):
        tag.decompose()
    title = (soup.title.string or "").strip() if soup.title and soup.title.string else ""
    root = soup.find("main") or soup.find("article") or soup.body or soup
    path: List[str] = []
    blocks: List[Block] = []
    for el in root.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "pre", "blockquote"]):
        txt = re.sub(r"\s+", " ", el.get_text(" ", strip=True))
        if not txt:
            continue
        if el.name.startswith("h") and len(el.name) == 2:
            level = int(el.name[1])
            del path[level - 1:]
            path.append(txt)
        elif len(txt) > 20:
            blocks.append(Block(text=txt, heading=" > ".join(path)))
    return title, blocks


def chunk_blocks(blocks: List[Block], target: int = TARGET_CHARS, maximum: int = MAX_CHARS) -> List[Chunk]:
    """
    Regroupe les paragraphes voisins d'une même section jusqu'à ~target caractères.
    Un chunk ne traverse jamais un changement de titre. Un paragraphe trop long
    est coupé par phrases, avec une phrase de recouvrement.
    """
    chunks: List[Chunk] = []
    current: List[str] = []
    cur_len = 0
    cur_page: Optional[int] = None
    cur_heading = ""

    def emit():
        nonlocal current, cur_len
        if current:
            chunks.append(Chunk(text="\n".join(current).strip(), page=cur_page, heading=cur_heading))
        current, cur_len = [], 0

    for block in blocks:
        if current and block.heading != cur_heading:
            emit()
        if not current:
            cur_page, cur_heading = block.page, block.heading
        pieces = [block.text]
        if len(block.text) > maximum:
            pieces, acc = [], []
            for sent in split_sentences(block.text):
                if acc and sum(len(s) for s in acc) + len(sent) > target:
                    pieces.append(" ".join(acc))
                    acc = acc[-OVERLAP_SENTENCES:] if OVERLAP_SENTENCES else []
                acc.append(sent)
            if acc:
                pieces.append(" ".join(acc))
        for piece in pieces:
            if current and cur_len + len(piece) > target:
                emit()
                cur_page, cur_heading = block.page, block.heading
            if not current:
                cur_page = block.page
            current.append(piece)
            cur_len += len(piece)
    emit()
    return [c for c in chunks if len(c.text) >= 20]
