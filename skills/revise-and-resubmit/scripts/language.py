"""Explicit language helpers; Japanese lengths are characters, never word proxies."""
import re


def add_language(parser):
    parser.add_argument("--lang", choices=("en", "ja"), default="en")


def count(text, lang="en"):
    return len(re.sub(r"\s", "", text)) if lang == "ja" else len(text.split())


def unit(lang):
    return "characters" if lang == "ja" else "words"


def ja_sentences(text):
    # Keep closing quotation marks with the sentence. ASCII decimals stay intact.
    return [m.group().strip() for m in re.finditer(
        r'.+?(?:[。！？!?]+[」』”\"]*|[.](?=\s|$)|$)', text, re.S)
        if m.group().strip()]


def visible_text(text):
    text = re.sub(r"```.*?```|~~~.*?~~~", " ", text, flags=re.S)
    text = re.sub(r"^\s*\[[^\]]+\]:\s*\S+.*$", "", text, flags=re.M)
    text = re.sub(r"\[([^\]]+)\]\([^\s)]*(?:\([^)]*\)[^)]*)*\)", r"\1", text)
    text = re.sub(r"https?://[^\s<>）「」]+", " ", text)
    return text


def ja_numbers(text):
    return re.findall(
        r"[A-Za-z][A-Za-z0-9._-]*[0-9][A-Za-z0-9._-]*|[¥￥$]?\d+(?:[.,]\d+)*(?:[%％]|万|億|[A-Za-z]+)?",
        visible_text(text))


FENCE = re.compile(r"\s*(```|~~~)")
HEADING = re.compile(r"#{1,6}\s")
LIST_ITEM = re.compile(r"\s*(?:[-*+]|\d+[.)])\s")


def blocks(text):
    """Blank-line paragraphs, except that a fenced code block is never split."""
    out, cur, fence = [], [], None
    for line in text.split("\n"):
        m = FENCE.match(line)
        if m and fence is None:
            fence = m.group(1)
        elif m and line.strip().startswith(fence):
            fence = None
        if not line.strip() and fence is None:
            if cur:
                out.append("\n".join(cur).strip()); cur = []
            continue
        cur.append(line)
    rest = "\n".join(cur)
    if fence is not None:  # an unclosed fence: fall back to blank-line paragraphs
        out.extend(p.strip() for p in re.split(r"\n\s*\n", rest) if p.strip())
    elif rest.strip():
        out.append(rest.strip())
    return out


def kind(block):
    lines = [l for l in block.split("\n") if l.strip()]
    body = [l for l in lines if not HEADING.match(l)]
    if not body:
        return "heading"
    if FENCE.match(body[0]):
        return "code"
    if all(l.lstrip().startswith("|") for l in body):
        return "table"
    if LIST_ITEM.match(body[0]) and all(LIST_ITEM.match(l) or l[:1] in " \t" for l in body):
        return "list"
    return "prose"


def split_lines(block, size, maximum):
    """Cut a table or list at line boundaries so no piece exceeds `maximum`."""
    out, buf = [], []
    for line in block.split("\n"):
        while size(line) > maximum:
            if buf:
                out.append("\n".join(buf)); buf = []
            cut = len(line) // 2
            while size(line[:cut]) > maximum:
                cut //= 2
            space = line.rfind(" ", 1, cut + 1)
            cut = space if space > 0 else cut
            out.append(line[:cut]); line = line[cut:]
        if buf and size("\n".join(buf + [line])) > maximum:
            out.append("\n".join(buf)); buf = []
        buf.append(line)
    if buf:
        out.append("\n".join(buf))
    return out


def ja_chunks(text, target=300, maximum=700):
    # Tables, lists and code are passed whole (cut at lines when too long) and never
    # merged with prose; a heading right before one stays attached to it.
    out, buf, heads = [], "", ""
    for para in blocks(text):
        k = kind(para)
        if k not in ("prose", "heading"):
            rest = buf[:len(buf) - len(heads)]
            if rest.strip():
                out.append(rest.strip())
            pieces = [para] if k == "code" else split_lines(para, len, maximum)
            pieces[0] = heads + pieces[0]
            out.extend(pieces)
            buf = heads = ""
            continue
        # Bound unpunctuated text too, without deleting characters or inserting spaces.
        for sentence in ja_sentences(para):
            while len(sentence) > maximum:
                if buf:
                    out.append(buf); buf = ""
                out.append(sentence[:target]); sentence = sentence[target:]
            if buf and len(buf) + len(sentence) + 2 > maximum:
                out.append(buf); buf = ""
            buf += sentence
            if len(buf) >= target:
                out.append(buf); buf = ""
        if buf:
            buf += "\n\n"
        heads = heads + para + "\n\n" if k == "heading" and buf.endswith(para + "\n\n") else ""
    if buf.strip():
        out.append(buf.strip())
    return out
