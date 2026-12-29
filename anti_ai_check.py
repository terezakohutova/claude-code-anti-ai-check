"""Mechanical check for "made by AI" tells in a finished text. Read-only, standard library only.

    python anti_ai_check.py --lang en post.md
    python anti_ai_check.py --lang en --channel google-rsa ads.txt
    python anti_ai_check.py --lang cs page.html
    python anti_ai_check.py --lang en - < draft.txt

It counts what can be counted: sentence dashes, stock phrases, leftover placeholders, chatbot
residue and channel character limits. It does not decide who wrote the text, and a PASS says
nothing about facts, voice or rhythm. That part belongs to the agent and to a person.

Exit codes: 0 PASS, 1 FAIL, 2 bad usage, 3 UNKNOWN (something could not be checked).
FAIL wins over UNKNOWN; both are listed. UNKNOWN is never a pass.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import unicodedata
from bisect import bisect_right
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path

__version__ = "1.0.0"
PASS, FAIL, USAGE, UNKNOWN = 0, 1, 2, 3
LANGS = ("en", "cs")
PHRASE_DIR = Path(__file__).resolve().parent / "phrases"
CLUSTER_MIN = 3        # this many different words from the cluster list make one warning
SHOW_MAX = 20          # findings of one kind that are printed in full

# channel -> field -> (limit, source). Only limits the platform documents itself.
RSA = "https://support.google.com/google-ads/answer/7684791"
EBAY = "https://developer.ebay.com/api-docs/user-guides/static/trading-user-guide/listing-title.html"
IG = ("https://developers.facebook.com/documentation/instagram-platform/"
      "instagram-graph-api/reference/ig-user/media")
LIMITS = {
    "google-rsa": {"headline": (30, RSA), "description": (90, RSA), "path": (15, RSA)},
    "ebay": {"title": (80, EBAY), "subtitle": (55, EBAY)},
    "instagram": {"caption": (2200, IG)},
}
CHANNELS = ("generic", *LIMITS)
LABEL = re.compile(r"\s*(?:(title|subtitle|headline|description|path)\s*\d{0,2}|([hdp])\d{1,2})\s*:\s*(.*)$", re.I)
SHORT = {"h": "headline", "d": "description", "p": "path"}

# Characters are written as code points so that no editor or hook rewrites them.
EM_LIKE = "\u2014\u2015\u2e3a\u2e3b\ufe58\ufe31"
EN_LIKE = "\u2012\u2013\u2212"
APOSTROPHES = "\u2018\u2019\u02bc\u00b4\u2032"
IGNORABLE = "\u034f\u115f\u1160\u3164\ufe0e\ufe0f"
BLOCK = set("""address article aside blockquote body caption center dd details dialog div dl dt fieldset figcaption
figure footer form h1 h2 h3 h4 h5 h6 head header hgroup hr html legend li main menu nav ol optgroup option p pre
section select summary table tbody td textarea tfoot th thead title tr ul""".split())
CODE = {"code", "pre", "kbd", "samp"}
HTML_TAGS = BLOCK | CODE | set("""a abbr area audio b base bdi bdo big br button canvas cite col colgroup data
datalist del dfn em embed font i iframe img input ins label link map mark meta meter noscript object output picture
progress q rp rt ruby s script search slot small source span strike strong style sub sup svg template time track tt
u var video wbr""".split())
FIELD_WORD = (r"(?:(?:first|last|full|sur)?names?|first|last|company|clients?|customers?|recipients?|dates?|prices?|amount|numbers?|url|links?|e-?mail|"
              r"phone|address|city|products?|brand|topic|title|year|month|author|role|insert|your|add|enter|"
              r"time|x+|n|n\u00e1zev|telefon|adresa|\u010d\u00e1stka|\u010d\u00edslo|jm[e\u00e9]no|p\u0159\u00edjmen\u00ed|firm[ay]|datum|cen[ay]|m\u011bsto|odkaz|doplnit|dopl\u0148te)")
# "[customer name]" and "[link here]" are gaps to fill in; "[to the city]" and "[last year]" are an editor's words
FIELD = re.compile(rf"(?!(?:the|an?|this|our|his|her|their|my|to|in|on|at|of|for|from|by|with|and|or|is|was|has)\b)"
                   rf"(?!(?:first|last) (?:year|month|time)\b)(?:\w+[ _-]){{0,2}}{FIELD_WORD}(?:[ _-](?:\w+)){{0,1}}", re.I)
FIELD_TAG = re.compile(rf"{FIELD_WORD}\b(?!-)|(?:your|insert|first|last|company|customer|client)-", re.I)
URL = re.compile(r"(?<!\w)(?:[A-Za-z][A-Za-z0-9+.-]{1,12}://|www\.)[^\s<>\"\[\]{}\u2012-\u2015]+")
# traces a chatbot leaves in links and references, looked for in the source, not only in the visible text
RESIDUE = re.compile(r"oaicite|contentReference|turn\d{1,3}(?:search|view|news|image)\d+|utm_source=(?:chatgpt|openai)", re.I)
DAY_MONTH = re.compile(r"(?:mon|tues|wednes|thurs|fri|satur|sun)day|january|february|march|april|may|june|july|august|"
                       r"september|october|november|december|(?:mon|tue|wed|thu|fri|sat|sun|jan|feb|mar|apr|jun|jul|aug|"
                       r"sept?|oct|nov|dec)\b|pond\w{2,3}|\u00fater\w{1,2}|st\u0159ed\w|\u010dtvrt\w{2,3}|p\u00e1t(?:ek|ku)|"
                       r"sobot\w|ned\u011bl\w|led(?:en|na|nu)|\u00fanoru?a?|b\u0159ez\w{1,2}|dub(?:en|na|nu)|"
                       r"kv\u011bt\w{1,2}|\u010derv(?:en|na|nu|enec|ence|enci)|srp(?:en|na|nu)|z\u00e1\u0159\u00ed|"
                       r"\u0159\u00edj(?:en|na|nu)|listopadu?|prosin(?:ec|ce|ci)", re.I)
AMOUNT_END = re.compile(r"\d[\d.,:]*\s?(?:[ap]\.m\.|(?:seconds?|minutes?|hours?|days?|weeks?|months?|years?|sekund\w?|"
                        r"minut\w?|hodin\w?|dn[\u00ed\u016fy]|t\u00fddn\w|m\u011bs\u00edc\w{0,2}|let|rok\w?)\b|"
                        r"[^\W\d]{1,3}\.?|[%$\u20ac\u00a3\u00b0])?$", re.I)
OPENERS = set("i the a an it we you they he she this that these and but so not no is my our".split())


@dataclass
class Finding:
    level: str   # FAIL, UNKNOWN, WARN, ALLOWED, NOTE
    line: int    # 0 = the text as a whole
    check: str
    detail: str


class Visible(HTMLParser):
    """Readable text of an HTML page as (character, line, is_code), plus the attributes people read or hear."""

    def __init__(self, source: str) -> None:
        super().__init__(convert_charrefs=True)
        self.lower_source = source.lower()
        self.out: list[tuple[str, int, bool]] = []
        self.extra: list[tuple[str, int, bool]] = []
        self.skip = self.code = self.title = 0
        self.fields: list[tuple[str, int]] = []
        self.images = 0

    def emit(self, s: str) -> None:
        if self.skip:
            return
        line = self.getpos()[0]
        to = self.extra if self.title else self.out
        for ch in s:
            to.append((ch, line, self.code > 0))
            line += ch == "\n"

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "template"):
            self.skip += 1
        if self.skip:
            return
        if tag not in HTML_TAGS and FIELD_TAG.match(tag) and f"</{tag}" not in self.lower_source:
            self.fields.append((self.get_starttag_text() or f"<{tag}>", self.getpos()[0]))
        self.emit("\n\n" if tag in BLOCK else "\n" if tag == "br" else "")
        self.title += tag == "title"
        self.code += tag in CODE
        self.images += tag in ("img", "canvas", "video")
        a = {k: v or "" for k, v in attrs}
        read = [a.get(k, "") for k in ("alt", "title", "placeholder", "aria-label", "aria-description")]
        kind = " ".join(a.get(k, "") for k in ("name", "property", "itemprop"))
        if tag == "meta" and re.search("description|title", kind, re.I):
            read.append(a.get("content", ""))
        if tag == "input" and a.get("type", "").lower() != "hidden":
            read.append(a.get("value", ""))
        if tag in ("option", "optgroup", "track"):
            read.append(a.get("label", ""))
        for s in filter(None, read):
            self.extra += [(c, self.getpos()[0], False) for c in "\n\n" + s]

    def handle_startendtag(self, tag, attrs):
        if tag in ("script", "style", "template"):
            return
        self.handle_starttag(tag, attrs)
        if tag == "title" or tag in CODE:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag in ("script", "style", "template"):
            self.skip = max(0, self.skip - 1)
            return
        self.emit("\n\n" if tag in BLOCK else "")
        if tag == "title":
            self.title = max(0, self.title - 1)
        if tag in CODE:
            self.code = max(0, self.code - 1)

    def handle_data(self, data):
        self.emit(data)


MD_TOKEN = re.compile(
    r"(?P<fence>^[ \t]{0,3}(?P<f>```|~~~)[^\n]*\n.*?(?:^[ \t]{0,3}(?P=f)[`~]*[ \t]*$|\Z))"
    r"|(?P<code>(?<![`\w])`[^`\n]{1,500}`(?!`))"
    r"|(?P<comment><!--.{0,2000}?-->)"
    r"|(?P<tag></?(?P<t>[A-Za-z][A-Za-z0-9]*)"
    r"(?:\s{1,9}[\w:@.-]{1,60}(?:\s?=\s?(?:\"[^\"<>]{0,900}\"|'[^'<>]{0,900}'|[^\s\"'<>]{1,300}))?){0,20}\s{0,9}/?>)"
    r"|(?P<entity>&(?:\#\d{1,7}|\#[xX][0-9a-fA-F]{1,6}|[A-Za-z][A-Za-z0-9]{1,30});)", re.M | re.S)


def read_markdown(raw: str) -> list[tuple[str, int, bool]]:
    """Plain text and Markdown: entities decoded, HTML tags and comments dropped, code marked."""
    out, line, pos = [], 1, 0

    def put(s, code=False):
        nonlocal line
        for ch in s:
            out.append((ch, line, code))
            line += ch == "\n"

    source = raw.lower()
    for m in MD_TOKEN.finditer(raw):
        put(raw[pos:m.start()])
        s = m.group(0)
        if m.group("fence") or m.group("code"):
            put(s, True)
        elif m.group("entity"):
            put(html.unescape(s))
        elif m.group("t") and FIELD.fullmatch(s[1:-1]) and f"</{m.group('t').lower()}" not in source:
            put(s)        # <address> with no closing tag is a gap to fill in, not HTML
        elif m.group("comment") or m.group("t").lower() in HTML_TAGS:
            tag = (m.group("t") or "").lower()
            if tag in BLOCK or tag == "br":
                out.append(("\n", line, False))
            line += s.count("\n")
        else:
            put(s)
        pos = m.end()
    put(raw[pos:])
    return out


def clean(chars, found: list[Finding]):
    """One readable form for every check: compatibility letters folded, invisible characters dropped."""
    out, hidden = [], {}
    for ch, line, code in chars:
        if ch < "\x7f":
            out.append((" " if ch != "\n" and ch.isspace() else ch, line, code))
            continue
        if unicodedata.category(ch) == "Cf" or ch in IGNORABLE:
            if ch not in "\u200d\ufe0e\ufe0f":   # these belong to emoji
                hidden.setdefault(f"U+{ord(ch):04X}", line)
            continue
        if ch in APOSTROPHES:
            ch = "'"
        elif ch in "\u2010\u2011":
            ch = "-"
        elif ch not in EM_LIKE + EN_LIKE + "\u00b5\u2026":
            ch = unicodedata.normalize("NFKC", ch)
        out += [(" " if c.isspace() else c, line, code) for c in ch]
    for code_point, line in hidden.items():
        found.append(Finding("WARN", line, "invisible character", f"{code_point}; ignored for the other checks"))
    return out


def squash(chars, markdown: bool):
    """Phrase view: whitespace is one character, Markdown marks are gone.
    space = same line, newline = next line, vertical tab = new paragraph."""
    text = "".join(c for c, _, _ in chars)
    drop = bytearray(len(text))
    if markdown:
        for rx in (r"(?m)^[ \t]{0,8}(?:(?:>|\#{1,6}|[-*+]|\d{1,3}[.)])[ \t]{1,4}|>){1,6}", r"[*_`~\[\\]",
                   r"\](?:\((?:[^()\n]|\([^()\n]*\)){0,500}\)|\[[^\]\n]{0,80}\])?"):
            for m in re.finditer(rx, text):
                drop[m.start():m.end()] = b"\1" * (m.end() - m.start())
    out, gap, gap_line = [], "", 0
    for i, (c, line, _) in enumerate(chars):
        if drop[i]:
            continue
        if c.isspace():
            gap += c
            gap_line = line
            continue
        if gap and out:
            out.append(("\v" if gap.count("\n") > 1 else "\n" if "\n" in gap else " ", gap_line))
        gap = ""
        out.append((c, line))
    return out


def load_phrases(lang: str) -> dict:
    data = json.loads((PHRASE_DIR / f"{lang}.json").read_text(encoding="utf-8"))

    def compile_(p: str) -> re.Pattern:
        # {start}: beginning of a sentence, line, cell or quotation. {gap}: the same sentence.
        # {sep}: what stands between the two halves of a contrast, also a dash or a new paragraph.
        p = p.replace("{start}", r"(?:^|[\n\v|.!?:])[^\w\n\v.!?]{0,5}")
        p = p.replace("{gap}", r"(?:[^.!?;\v]|\.(?=\d))")
        p = p.replace("{sep}", r"(?: ?[.,;:!\u2012-\u2015]['\"\u201c\u201d]{0,2}[ \n\v]?| ?-{2,3} ?| - |\v)")
        # a space in a pattern also matches a line break, inside a [class] as well as outside
        p = re.sub(r"\[(?:\\.|[^\]])*\]| ",
                   lambda m: r"[ \n]" if m.group(0) == " " else m.group(0).replace(" ", r" \n"), p)
        return re.compile(p, re.I)

    return {"fail": [(n, compile_(p)) for n, p in data["fail"]],
            "warn": [(n, compile_(p)) for n, p in data["warn"]],
            "cluster": [compile_(w) for w in data["cluster"]]}


def around(text: str, a: int, b: int, width: int = 22) -> str:
    s = text[max(0, a - width):b + width]
    return ("..." if a > width else "") + " ".join(s.split()) + ("..." if b + width < len(text) else "")


def allowed_spans(text: str, phrases: tuple[str, ...], marks: str) -> list[tuple[int, int, int]]:
    """Where the --allow phrases stand: (start, end, which). Spaces, letter case, curly quotes and
    Markdown marks do not matter, everything else has to be the same."""
    def fold(s):
        for i, c in enumerate(s):
            if not c.isspace() and c not in marks:
                yield "'" if c in APOSTROPHES else '"' if c in "\u201c\u201d\u201e" else c.lower()[:1], i

    pairs = list(fold(text))
    flat, spans = "".join(c for c, _ in pairs), []
    for which, phrase in enumerate(phrases):
        want = "".join(c for c, _ in fold(unicodedata.normalize("NFKC", phrase)))
        at = flat.find(want) if want else -1
        while at >= 0:
            a, b = pairs[at][1], pairs[at + len(want) - 1][1] + 1
            if not (text[a - 1:a].isalnum() and text[a].isalnum() or text[b - 1].isalnum() and text[b:b + 1].isalnum()):
                spans.append((a, b, which))
            at = flat.find(want, at + len(want))
    return spans


def check_dashes(text, original, mode, add):
    if mode == "off":
        add("NOTE", None, "dash", "dash check is off")
        return
    hard = "FAIL" if mode == "fail" else "WARN"
    text = URL.sub(lambda m: "u" * len(m.group(0)), text)
    hits: dict[int, tuple[str, int, str]] = {}
    for m in re.finditer(f"[{EM_LIKE}]", text):
        a, b = m.span()
        near = text[max(0, a - 60):a]
        before = near[near.rfind("\n") + 1:].strip()
        after = text[b:b + 40].split("\n")[0].strip()
        if re.search(r"\d,$", text[max(0, a - 2):a]) or (before.endswith("|") or not before) and (after[:1] in ("|", "")):
            continue                                       # a price (200,-) or an empty table cell
        credit = after[:1].isupper() and (not before.strip("> ") or before[-1] in "\"\u201c\u201d")
        hits[a] = ("WARN" if credit else hard, b, "before an attribution?" if credit else "")
    listed = len(re.findall(rf"(?m)^[ \t]{{0,9}}[{EN_LIKE}] ", text))
    for m in re.finditer(rf"(?<=\S)(\s{{0,9}})([{EN_LIKE}])(\s{{0,9}})(?=\S)", text):
        a, b = m.span(2)
        before, after = text[max(0, m.start() - 30):m.start()].rstrip("*_"), text[m.end():m.end() + 30].lstrip("*_")
        head = text[max(0, a - 60):a].split("\n")[-1].strip()
        tail = text[b:b + 60].split("\n")[0].strip()
        if head[-1:] in ("", "|", ">") and tail[:1] in ("", "|"):
            continue                                       # an empty table cell
        item = tail[:1].isupper() or listed > 1
        if not head.strip("> ") and item or head[-1:] in tuple("\"\u201c\u201d") and tail[:1].isupper():
            hits[a] = ("WARN", b, "a list or an attribution?")
            continue
        if re.search(r"\d,$", before):
            continue                                       # a price (200,-)
        left = re.search(r"[^\W_]*\W?$", before).group(0)
        right = re.match(r"[^\W_]*", after).group(0)
        if m.group(1) or m.group(3):
            if m.group(2) == "\u2212" and (len(left) < 2 or right[:1].isdigit()):
                continue                                   # arithmetic
            number = re.match(r"[$\u20ac\u00a3]?\d", after)
            day = DAY_MONTH.match(re.sub(r"^(?:ve?|od|do) ", "", after))
            names = left[:1].isupper() and right[:1].isupper() and left.lower() not in OPENERS and right.lower() not in OPENERS
            if (names or AMOUNT_END.search(before) and (number or right in ("present", "now", "today", "dosud", "dnes"))
                    or (number or day) and re.search(r"\d\.?$", before)
                    or (number or day) and DAY_MONTH.fullmatch(left)):
                hits[a] = ("WARN", b, "a range or a pair?")
            else:
                hits[a] = (hard, b, "")
        elif left[:1].islower() and right[:1].islower():
            hits[a] = ("WARN", b, "a compound or a dash?")
    for m in re.finditer(r"(?<=[^\s|:-])(?:-{2,3}(?=[^\s|>-])|[ \t]{1,9}-{2,3}(?:[ \t]{1,9}(?=[^\s|-])|\n(?=\w)|(?=[\"'*(\u201c\u201e])))", text):
        hits[m.start()] = (hard, m.end(), "")
    for a, (level, b, why) in sorted(hits.items()):
        add(level, a, "dash", (why + " " if why else "") + around(original, a, b), b)
    spaced = [m.start() for m in re.finditer(r"(?<=[^\W\d]) {1,9}- {1,9}(?=[^\W\d])", text)]
    if spaced:
        add("WARN", spaced[0], "dash", f"spaced hyphen used as a dash, {len(spaced)}x")


def check_placeholders(text, original, lang, add):
    text = URL.sub(lambda m: "u" * len(m.group(0)), text)
    starts = [0] + [m.end() for m in re.finditer("\n", text)]
    defined = {m.group(1).lower() for m in re.finditer(r"(?m)^[ \t]{0,3}\[([^\]\n]{1,80})\]:", text)}
    hits: list[tuple[int, int, str]] = []
    for m in re.finditer(r"\[([^\]\[]{0,80})\]", text):
        a, b = m.span()
        inner, after = m.group(1).strip(), text[b:b + 90]
        lead = text[starts[bisect_right(starts, a) - 1]:a][-20:]
        reference = re.match(r"\[([^\]\n]{0,80})\]", after)
        if re.match(r"(?:insert|your|add|enter|doplnit)\b", inner, re.I) and not after.startswith(":"):
            hits.append((a, b, "FAIL"))                    # [insert link](...) is a leftover too
        elif (after.startswith("(") or (reference and (reference.group(1) or inner).lower() in defined)
              or inner.lower() in defined or re.fullmatch(r"[\^!][\w -]+|[\d\s,;.:-]*|sic|\u2026", inner, re.I)
              or (inner in ("x", "X", "") and re.fullmatch(r"\s*(?:[-*+]|\d+[.)])\s+", lead))):
            continue
        else:
            hits.append((a, b, "FAIL" if FIELD.fullmatch(inner) else "WARN"))
    rules = [(r"\{\{[^}]{0,300}\}\}|\{%[^}]{0,300}%\}|<%[^>]{0,300}%>", "FAIL"),
             (r"(?<![{$])\{[A-Za-z_][\w .-]{0,40}\}(?!\})", "FAIL"),
             (r"(?<![\w%])%{1,2}[A-Za-z][A-Za-z_]{2,40}%{1,2}(?!\w)", "FAIL"),
             (rf"\$\{{?(?:[A-Za-z]+_)?(?i:{FIELD_WORD})\b\}}?|(?<!_)__(?=[A-Z_]{{1,60}}__)(?:[A-Z]+_)?(?i:{FIELD_WORD})__", "FAIL"),
             (r"\b(?:TODO|TBD|TBC|FIXME)\b", "FAIL"), (r"\bXXX+\b(?!\. [^\W\dA-Z])", "FAIL"), (r"(?i:\blorem ipsum\b)", "FAIL"),
             (r"\bINSERT (?!INTO\b|OVERWRITE\b)[A-Z ]{2,40}\b|(?i:\binsert (?:your |the )?(?:\w+ )?"
              r"(?:text|name|link|image|logo|photo|date|price|copy|quote|title|headline|number|address) here\b)", "FAIL"),
             (r"(?i:\b(?:company|customer|client|first|last|brand|product|business) name here\b)", "FAIL"),
             (r"(?i:\b(?:dear|hi|hello) (?:customer|client|first|last|your|recipient) name\b)", "FAIL"),
             (r"\b(?:Dear|Hi|Hello) Name\b|\*\|[^|\n]{1,60}\|\*", "FAIL"),
             (r"(?i:\byour (?:company|brand|product|business) name\b)", "WARN"),
             (r"\bYour (?:Company|Brand) Name\b", "FAIL"),
             (r"(?<![_\w])_{3,}(?![_\w])", "WARN")]
    if lang == "cs":
        rules.append((r"(?i:(?:(?<=[:=(])|(?<=[:=(] )|(?m:^))dopl(?:nit|\u0148te)\b(?=\s*(?:[.):!]|$)))", "FAIL"))
    for rx, level in rules:
        hits += [(m.start(), m.end(), level) for m in re.finditer(rx, text, re.M)
                 if m.group(0).strip("_") or text[starts[bisect_right(starts, m.start()) - 1]:m.start()].strip()]
    hits += [(m.start(), m.end(), "FAIL") for m in re.finditer(r"[<\u00ab]([^<>\u00ab\u00bb\n@:=/]{1,60})[>\u00bb]", text)
             if FIELD.fullmatch(m.group(1).strip())]
    end = 0
    for a, b, level in sorted(hits, key=lambda h: (h[0], -h[1], h[2])):
        if a >= end:
            end = b
            found = " ".join(original[a:b].split())
            add(level, a, "placeholder", found if level == "FAIL" else f"{found} (a gap to fill in, or meant?)", b)


def check_letters(text, add):
    """A Cyrillic or Greek look-alike inside a Latin word hides it from every phrase list."""
    if not re.search("[\u0370-\u052f]", text):
        return
    for m in re.finditer(r"[^\W\d_]{2,}", text):
        kinds = {unicodedata.name(c, "?").split()[0] for c in set(m.group(0))}
        if "LATIN" in kinds and kinds & {"CYRILLIC", "GREEK"} and (len(m.group(0)) > 2 or "CYRILLIC" in kinds):
            add("FAIL", m.start(), "mixed alphabets", f"{m.group(0)[:40]!r} mixes Latin and look-alike letters", m.end())


def check_language(text, lang, add):
    """UNKNOWN when function words of another language outnumber those of the chosen one."""
    lists = json.loads((PHRASE_DIR / "languages.json").read_text(encoding="utf-8"))
    words = [w.split("'")[0] for w in re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)?", text)
             if w == w.lower()]                            # names such as Las Vegas say nothing
    seen = set(words)
    own = set(lists.get(lang, ()))
    other, lead = "", 0
    for k, v in lists.items():
        theirs, ours = set(v) - own, own - set(v)          # only words the two languages do not share
        n, mine = sum(w in theirs for w in words), sum(w in ours for w in words)
        if k == "sk" and lang == "cs":
            n += sum(bool(re.search("[\u013e\u013a\u0155\u00f4\u00e4]", w)) for w in seen)
        if k != lang and n > mine and n - mine > lead and (len(seen & theirs) >= 2 or n >= 2 and k == "sk"):
            other, lead = k, n - mine
    letters = [c for c in text if c.isalpha()]
    foreign = sum(not unicodedata.name(c, "LATIN").startswith(("LATIN", "FEMININE", "MASCULINE", "MICRO")) for c in letters)
    if other:
        add("UNKNOWN", None, "language", f"looks like '{other}', not '{lang}'; the phrase list may not apply")
    elif foreign * 2 > len(letters):
        add("UNKNOWN", None, "language", f"mostly not Latin letters; the '{lang}' phrase list does not apply")


def check_limits(text, channel, field, limit, add):
    """Lengths are counted on the text as written, one per code point."""
    if limit is not None and len(text.strip()) > limit:
        add("FAIL", None, "length", f"{len(text.strip())} > {limit} (--limit)")
    fields = LIMITS.get(channel)
    if not fields:
        return
    rows, spare = [], []
    if channel == "instagram":
        rows = [(None, "caption", text.strip())]
    else:
        for n, raw in enumerate(text.split("\n"), 1):
            if not raw.strip():
                continue
            m = LABEL.match(raw)
            name = (m.group(1) or SHORT[m.group(2).lower()]).lower() if m else None
            if name in fields:
                rows.append((n, name, m.group(3).strip()))
            elif field:
                rows.append((n, field, raw.strip()))
            elif not m or channel == "google-rsa":
                spare.append((n, raw.strip()))
        if channel == "ebay" and spare and not any(name == "title" for _, name, _ in rows):
            rows.append((spare[0][0], "title", spare[0][1]))
        elif channel == "google-rsa":
            for n, _ in spare:
                add("UNKNOWN", n, "length", "unlabelled line; write 'H1: ...', 'D1: ...', 'P1: ...' or use --field")
    for n, name, value in rows:
        size = sum(2 if channel == "google-rsa" and unicodedata.east_asian_width(c) in "WF" else 1 for c in value)
        top, src = fields[name]
        if size > top:
            add("FAIL", n, "length", f"{name} {size} > {top} ({src})")
    if not rows:
        add("UNKNOWN", None, "length", f"no {' / '.join(fields)} found, nothing measured")


def check(raw: str, lang: str, channel: str = "generic", field: str | None = None, limit: int | None = None,
          is_html: bool = False, dashes: str = "fail", allow: tuple[str, ...] = ()) -> list[Finding]:
    found: list[Finding] = []
    raw = unicodedata.normalize("NFC", raw.replace("\r\n", "\n").replace("\r", "\n"))
    if is_html:
        page = Visible(raw)
        page.feed(raw)
        page.close()
        images = page.images
        chars = clean(page.out + page.extra, found)
        body = "".join(c for c, _, _ in page.out)
        measured = "\n".join(filter(None, (" ".join(p.split()) for p in re.split(r"\n\s*\n", body))))
        found += [Finding("FAIL", line, "placeholder", tag) for tag, line in page.fields]
    else:
        images = len(re.findall(r"!\[[^\]\n]{0,300}\]\(|<img\b", raw))
        chars = clean(read_markdown(raw), found)
        measured = raw
    if images:
        found.append(Finding("NOTE", 0, "images", f"{images} in the text; words inside them were not read"))
    text = "".join(c for c, _, _ in chars)
    if not re.search(r"\w", text):
        return found + [Finding("UNKNOWN", 0, "input", "no readable text, nothing was checked")]

    view = squash(chars, markdown=not is_html)
    flat = "".join(c for c, _ in view)
    used: set[int] = set()

    def adder(line_of, spans=()):
        def add(level, where, name, detail, end=None):
            if end is not None and level in ("FAIL", "WARN"):
                for a, b, which in spans:
                    if a <= where and end <= b:
                        used.add(which)
                        level = "ALLOWED"
            found.append(Finding(level, 0 if where is None else line_of(where), name, detail))
        return add

    for n, line in enumerate(raw.split("\n"), 1):
        for m in RESIDUE.finditer(line):
            found.append(Finding("FAIL", n, "chatbot leftover", f'"{m.group(0)}"'))
    add = adder(lambda i: chars[i][1], allowed_spans(text, allow, "*`~"))
    masked = "".join("c" if code and c != "\n" else c for c, _, code in chars)
    code_letters = sum(code and c.isalnum() for c, _, code in chars)
    if code_letters:
        if code_letters * 2 > sum(c.isalnum() for c in text):
            add("UNKNOWN", None, "code", "most of the text is marked as code, where dashes and placeholders are not checked")
        else:
            add("NOTE", None, "code", "dashes and placeholders inside code were not checked")
    check_dashes(masked, text, dashes, add)
    check_placeholders(masked, text, lang, add)
    check_letters(text, add)
    check_language(flat, lang, add)
    check_limits(measured, channel, field, limit, adder(lambda n: 0 if is_html else n))

    phrases = load_phrases(lang)
    add = adder(lambda i: view[i][1], allowed_spans(flat, allow, "*_`~[]\\"))
    for level in ("fail", "warn"):
        for name, rx in phrases[level]:
            for m in rx.finditer(flat):
                hit = re.sub(r"^\W+", "", m.group(0))
                a = m.end() - len(hit)
                add(level.upper(), a, name, f'"{" ".join(hit.split())}" in: {around(flat, a, m.end())}', m.end())
    cluster = [m.group(0).lower() for rx in phrases["cluster"] if (m := rx.search(flat))]
    if len(cluster) >= CLUSTER_MIN:
        add("WARN", None, "word cluster", f"{len(cluster)} stock words together: {', '.join(cluster)}")
    for which, a in enumerate(allow):
        if which not in used:
            add("NOTE", None, "--allow", f'"{a}" did not cover any finding')
    return found


def verdict(found: list[Finding], strict: bool = False) -> tuple[str, int]:
    levels = {f.level for f in found}
    if "FAIL" in levels or (strict and "WARN" in levels):
        return "FAIL", FAIL
    if "UNKNOWN" in levels:
        return "UNKNOWN", UNKNOWN
    return "PASS", PASS


def broken_text(raw: str, piped: bool) -> bool:
    """Text that was decoded wrongly on the way here has lost the characters this script looks for."""
    if re.search("\ufffd|\u00e2\u20ac|\u00d4\u00c7|\u00c3[\u0080-\u00bf\u2018-\u2122]|"
                 "[\u0102\u0139\u00c4][\u00a1-\u00bf\u02c7\u02d8-\u02dd\u2013-\u203a\u2122]", raw):
        return True
    if not piped:
        return False
    text = re.sub(r"\S+[./]\S*\?\S*", "", raw)               # addresses with a query
    return bool(re.search(r"[^\W\d]\?{1,3}[a-z]|\w \?{1,3} \w", text))


def main(argv=None) -> int:
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="Mechanical check for 'made by AI' tells (PASS / FAIL / UNKNOWN).")
    p.add_argument("files", nargs="+", help="text, Markdown or HTML files; - reads standard input")
    p.add_argument("--lang", required=True, choices=LANGS)
    p.add_argument("--channel", default="generic", choices=CHANNELS)
    p.add_argument("--field", choices=sorted({f for v in LIMITS.values() for f in v}),
                   help="treat every unlabelled line as this field")
    p.add_argument("--limit", type=int, help="your own character limit for the whole text")
    p.add_argument("--html", action="store_true", help="read as HTML (automatic for .html, .htm, .xhtml)")
    p.add_argument("--dashes", default="fail", choices=("fail", "warn", "off"))
    p.add_argument("--allow", action="append", default=[], metavar="PHRASE",
                   help="accept this phrase or whole quotation wherever it stands; stays visible in the output")
    p.add_argument("--strict", action="store_true", help="warnings fail too")
    p.add_argument("--version", action="version", version=__version__)
    a = p.parse_args(argv)
    if a.field and a.field not in LIMITS.get(a.channel, {}):
        p.error(f"--field {a.field} does not belong to --channel {a.channel}")
    if a.limit is not None and a.limit < 1:
        p.error("--limit must be at least 1")

    try:
        load_phrases(a.lang)
        json.loads((PHRASE_DIR / "languages.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        p.error(f"cannot read the phrase lists in {PHRASE_DIR}: {e}")

    codes = []
    for name in a.files:
        try:
            data = sys.stdin.buffer.read() if name == "-" else Path(name).read_bytes()
        except OSError as e:
            print(f"UNKNOWN  {name}\n  [UNKNOWN] input: cannot read the file ({e.strerror})\n")
            codes.append(UNKNOWN)
            continue
        try:
            raw = data.decode("utf-8-sig")
            if "\x00" in raw:
                raise ValueError
        except ValueError:
            print(f"UNKNOWN  {name}\n  [UNKNOWN] input: not UTF-8 text (a PDF, a Word file or another encoding?)\n")
            codes.append(UNKNOWN)
            continue
        if broken_text(raw, name == "-"):
            print(f"UNKNOWN  {name}\n  [UNKNOWN] input: characters were damaged on the way (wrong encoding, or a "
                  "PowerShell pipe); pass the file name instead\n")
            codes.append(UNKNOWN)
            continue
        page = r"\s*<(?:!doctype html|html)\b"
        piece = r"(?s)\s*<(?:body|head|p|div|h[1-6]|section|article|ul|table)\b.*>\s*$"
        is_html = (a.html or name.lower().endswith((".html", ".htm", ".xhtml"))
                   or bool(re.match(page, raw, re.I)) or name == "-" and bool(re.match(piece, raw, re.I)))
        found = check(raw, a.lang, a.channel, a.field, a.limit, is_html, a.dashes, tuple(a.allow))
        word, code = verdict(found, a.strict)
        codes.append(code)
        print(f"{word}  {name}  lang={a.lang} channel={a.channel}")
        rank = ["FAIL", "UNKNOWN", "WARN", "ALLOWED", "NOTE"]
        shown: dict[tuple[str, str], int] = {}
        for f in sorted(found, key=lambda f: (rank.index(f.level), f.line)):
            key = (f.level, f.check)
            shown[key] = shown.get(key, 0) + 1
            if shown[key] <= SHOW_MAX:
                print(f"  {'line ' + str(f.line) if f.line else 'text':<9}[{f.level}] {f.check}: {f.detail}")
        for (level, name_), n in shown.items():
            if n > SHOW_MAX:
                print(f"  text     [{level}] {name_}: and {n - SHOW_MAX} more")
        if code == PASS:
            print("  Mechanical checks only. Facts, voice, rhythm and visuals still need a reader.")
        print()
    return FAIL if FAIL in codes else UNKNOWN if UNKNOWN in codes else PASS


if __name__ == "__main__":
    sys.exit(main())
