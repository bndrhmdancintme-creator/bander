"""Term lists: the words of a field (an editing app, a trade) that Whisper tends to mishear, matched against what it
heard after transcribing. Never passed to Whisper as a prompt or hotwords: in tests that made it invent lines.

A list is references/terms/<name>.txt (or any file in the same format): one term per line, optionally followed by
mishearings seen on real recordings. A known mishearing gets a suggested fix that `fix.py ... names` applies with the
name suggestions; any other heard run of three or more characters that differs from a term in one character is
only flagged ("maybe the term X?"), because a one-character neighbour is often a real word.
"""
import re
from pathlib import Path

LISTS = Path(__file__).resolve().parent.parent / "references" / "terms"
# characters that make a one-character-off match a different, ordinary phrase rather than a misheard term
FUNCTION_CHARS = set("的了是在一个我你他她它这那就也都和把被给让着过吗呢吧啊么到说要会能")
PUNCT = re.compile(r"[\s,.!?;:，。！？；：、…\"'“”‘’()（）]")


def load(name):
    """{term: [mishearings]} from a list name (capcut-zh) or a path."""
    path = Path(name)
    if not path.is_file():
        path = LISTS / f"{name}.txt"
    if not path.is_file():
        have = ", ".join(sorted(p.stem for p in LISTS.glob("*.txt"))) or "none"
        raise SystemExit(f"no term list {name!r}; lists here: {have}, or give the path of a file in the same format")
    terms = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            parts = line.split()
            terms[parts[0]] = parts[1:]
    return terms


def suggestions(words, terms, list_name):
    """Review items for heard text that looks like a term. Works on the characters of all words joined, so a term
    Whisper split into several words ("关 键 针") is found; the item spans those words and the fix rewrites only the
    characters of the term inside them."""
    chars, owner = [], []
    for i, w in enumerate(words):
        for c in w["w"]:
            if not PUNCT.match(c):
                chars.append(c)
                owner.append(i)
    text = "".join(chars)
    out, taken = [], set()

    def add(a, b, why, right=None):
        i, j = owner[a], owner[b - 1]
        if any(k in taken for k in range(i, j + 1)):
            return
        item = {"i": i, "to": j, "why": why} if j > i else {"i": i, "why": why}
        if right is not None:
            # the words' own text with the misheard characters replaced, so text around the term stays as heard
            joined = "".join(w["w"] for w in words[i:j + 1])
            heard = text[a:b]
            pos = joined.find(heard)
            item["fix"] = joined[:pos] + right + joined[pos + len(heard):] if pos >= 0 else right
        out.append(item)
        taken.update(range(i, j + 1))

    exact = set()
    for term in terms:
        for m in re.finditer(re.escape(term), text):
            exact.update(range(m.start(), m.end()))
    for term, wrong in terms.items():
        for bad in wrong:
            for m in re.finditer(re.escape(bad), text):
                add(m.start(), m.end(), f"looks like the {list_name} term {term} (heard {bad})", term)
    for term in terms:
        n = len(term)
        if n < 3:
            continue
        for a in range(0, len(text) - n + 1):
            heard = text[a:a + n]
            diff = [k for k in range(n) if heard[k] != term[k]]
            if len(diff) != 1 or any(k in exact for k in range(a, a + n)):
                continue
            if heard[diff[0]] in FUNCTION_CHARS or not re.match(r"[\u4e00-\u9fff]", heard[diff[0]]):
                continue
            add(a, a + n, f"maybe the {list_name} term {term}? (heard {heard})")
    return out


def merge(review, found):
    """Add term items to a review list. An older item on the same words (often "unsure") is folded into the new
    one, so each word is listed once. Returns the new list and how many items were added."""
    added = 0
    for item in found:
        a, b = item["i"], item.get("to", item["i"])
        if any(r.get("why") == item["why"] and r["i"] == a for r in review):
            continue
        old = [r for r in review if not (r.get("to", r["i"]) < a or r["i"] > b)]
        if old:
            extra = "; ".join(r["why"] for r in old if "fix" not in r)
            item = dict(item, why=item["why"] + ("; " + extra if extra else ""))
            review = [r for r in review if r not in old or "fix" in r]
        review.append(item)
        added += 1
    return sorted(review, key=lambda r: r["i"]), added
