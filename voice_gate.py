"""voice-gate: check a draft against your own writing and against how people wrote before ChatGPT.

Commands
  build         python voice_gate.py build --writing DIR [--documents DIR] [--profile PATH]
                Builds your personal baseline from your own writing (.txt, .md, .eml, .jsonl files).
  check         python voice_gate.py check FILE [--voice casual|business|document] [--json]
                python voice_gate.py check - (reads stdin)
                Add --public-only to run without a personal baseline (shape checks are skipped).
  build-public  python voice_gate.py build-public --source NAME KIND PATH [--source ...] --out PATH
                Rebuilds the pre-2023 structure rates from public datasets you downloaded yourself.

Exit code 0 = pass, 1 = fix these, 2 = error. The check prints findings and counts, quoting only short
fragments of the draft. Nothing is sent anywhere; everything runs on your machine.
"""
import argparse, collections, json, math, os, re, statistics, sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

VERSION = "1.0.0"
HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_PROFILE = os.path.join(HERE, "baseline", "profile.json")
DEFAULT_PUBLIC = os.path.join(HERE, "data", "public-profile.json")
DEFAULT_KNOWN = os.path.join(HERE, "known-terms.txt")

WORD = re.compile(r"[A-Za-z][A-Za-z'\u2019-]*[A-Za-z]|[A-Za-z]")
SENT_SPLIT = re.compile(r"(?<=[.!?])[\"'\u201d)]*\s+(?=[\"'\u201c(]?[A-Z0-9])")
CONTRACTION = re.compile(r"\b\w+['\u2019](?:t|s|re|ve|ll|d|m)\b", re.I)

# ---------------------------------------------------------------------------
# 1. Hard phrases: flagged every time, even if you once wrote them. These are the loudest machine tells.
# ---------------------------------------------------------------------------
HARD_PHRASES = [
    (r"\bdelv(e|es|ed|ing)\b", "delve"),
    (r"\btapestry\b", "tapestry"),
    (r"\ba testament to\b|\btestament to\b", "testament to"),
    (r"\bin today'?s (fast[- ]paced|digital|ever[- ]changing|modern) ", "in today's fast-paced world"),
    (r"\bin the (ever[- ]evolving|rapidly evolving) (world|landscape|realm)\b", "ever-evolving landscape"),
    (r"\bit'?s (important|worth|crucial|essential) to (note|remember|understand|recognize)\b", "it's important to note"),
    (r"\bworth (noting|knowing|mentioning|saying|flagging|stating)\b", "worth noting"),
    (r"\b(it'?s|this is|that'?s) not (just|merely|only|simply)\b[^.?!]{0,80}\b(it'?s|but|it is)\b", "not just X, it's Y"),
    (r"\bnot (only|just) [^.?!]{3,80}\bbut (also)?\b", "not only X but also Y"),
    (r"\b(isn'?t|aren'?t|wasn'?t|doesn'?t|don'?t) about [^.?!]{3,60}[.;,] (it'?s|they'?re|it is) about\b", "isn't about X, it's about Y"),
    (r"\bnavigate (the|this|these) (complexit|landscape|challenge)", "navigate the complexities"),
    (r"\b(unlock|unleash|elevate|supercharge|streamline|empower)s?\b", "marketing verb (unlock, elevate, empower)"),
    (r"\bgame[- ]chang(er|ing)\b", "game-changer"),
    (r"\bseamless(ly)?\b", "seamless"),
    (r"\bI hope this (email|message) finds you well\b", "I hope this finds you well"),
    (r"\bas an ai\b|\bas a language model\b", "chatbot residue"),
    (r"\b(great|excellent|fantastic) question\b", "chatbot praise"),
    (r"\blet'?s dive in\b|\bdive (deep )?into\b", "dive in"),
    (r"\bat the end of the day\b", "at the end of the day"),
    (r"\bin conclusion\b|\bto sum up\b|\bin summary\b", "wrap-up line"),
    (r"\bwhether you'?re [^.?!]{3,60} or [^.?!]{3,60}, ", "whether you're A or B"),
    (r"\bbeyond (just |merely )?[a-z]+, (it|we|they)\b", "beyond X"),
    (r"\bhere'?s the (thing|kicker|catch|truth)\b", "here's the thing"),
    (r"\bquietly\b", "quietly (drama adverb)"),
    (r"\b(honestly|frankly|candidly)[,:]", "honesty label"),
]

# ---------------------------------------------------------------------------
# 2. Watch-list words: words AI text overuses. Allowed only if you used the word 3+ times in your own writing.
# ---------------------------------------------------------------------------
WATCH = set("""
pivotal crucial vital paramount intricate multifaceted nuanced comprehensive robust holistic transformative
innovative cutting-edge groundbreaking revolutionary scalable synergy leverage leveraging utilize utilizes utilizing
underscore underscores underscored highlight highlights highlighting showcase showcases showcasing foster fosters fostering
garner garnered bolster bolstered enhance enhances enhancing facilitate facilitates facilitating endeavor realm landscape
journey ecosystem testament plethora myriad array tapestry beacon cornerstone linchpin paradigm spearhead orchestrate
meticulous meticulously seamlessly effortlessly invaluable indispensable noteworthy commendable remarkable captivating
vibrant bustling elevate elevated unveil unveiled embark embarked ever-evolving fast-paced interplay interwoven
underpin underpinned resonate resonates arguably ultimately notably importantly moreover furthermore additionally consequently
thus hence whilst amidst nevertheless nonetheless aforementioned
""".split())
TRIAD_NOTE = re.compile(r"\b(\w+(?: \w+)?), (\w+(?: \w+)?),? and (\w+(?: \w+)?)\b")
NOT_PROSE = re.compile(
    r"https?://\S+|www\.\S+|\S+@\S+"
    r"|\b[\w-]+(?:\.[\w-]+)+\.(?:com|org|net|io|ai|co|us|edu|gov|dev|app)\S*"
    r"|\b[\w-]+\.(?:com|org|net|io|ai|co|us|edu|gov|dev|app)\b\S*")

# ---------------------------------------------------------------------------
# 3. Sentence shape measures, compared against the 5th to 95th percentile of your own writing.
# ---------------------------------------------------------------------------
LABELS = {
    "sent_mean": "average sentence length (words)", "sent_sd": "variety in sentence length",
    "short_pct": "share of very short sentences", "long_pct": "share of long sentences",
    "contr_per100": "contractions per 100 words", "comma_per_sent": "commas per sentence",
    "question_pct": "share of questions", "exclaim_pct": "share of exclamations",
    "semicolon_per100": "semicolons per 100 words", "you_i_per100": "I, you, we per 100 words",
    "para_words": "words per paragraph",
}

# ---------------------------------------------------------------------------
# 4. Structure habits, counted per 1,000 words, compared against pre-2023 public writing and your own.
# ---------------------------------------------------------------------------
TRANS = re.compile(r"\b(moreover|furthermore|additionally|consequently|nevertheless|nonetheless|thus|hence|notably|importantly|ultimately|arguably|indeed)\b", re.I)
PIVOT = re.compile(
    r"\b(not (only|just|merely|simply)\b[^.?!]{2,80}\b(but|it'?s|it is)\b"
    r"|(isn'?t|aren'?t|wasn'?t|weren'?t|doesn'?t|don'?t|didn'?t) (just|only|merely|simply|about)\b[^.?!]{2,80}[,;.] ?(it'?s|they'?re|but|it is)\b"
    r"|it'?s not [^.?!]{2,60}[,;.] it'?s\b)", re.I)
TRIAD = re.compile(r"\b[A-Za-z][\w'-]*(?: [A-Za-z][\w'-]*){0,2}, [A-Za-z][\w'-]*(?: [A-Za-z][\w'-]*){0,2},? (?:and|or) [A-Za-z][\w'-]*(?: [A-Za-z][\w'-]*){0,2}\b")
BULLET = re.compile(r"(?m)^\s*(?:[-*\u2022]|\d+[.)])\s+\S")
RATE_KEYS = ["emdash", "endash_spaced", "semicolon", "colon", "paren", "question", "transitions", "contrast_pivot", "triad",
             "bullets", "bold", "however_start", "abstract_start", "exclaim"]
STRUCT_LABEL = {
    "emdash": "em dashes", "endash_spaced": "spaced en dashes used as dashes", "semicolon": "semicolons", "colon": "colons",
    "paren": "parentheses", "question": "questions", "transitions": "stacked transition words (moreover, furthermore, thus...)",
    "contrast_pivot": "'not X, it's Y' pivots", "triad": "three-item lists", "bullets": "bullet lines", "bold": "bold markers",
    "however_start": "sentences opening with However", "abstract_start": "sentences opening with In/By/With plus an abstract phrase",
    "exclaim": "exclamation marks",
}
AI_KEYS = ("emdash", "transitions", "contrast_pivot", "triad", "bold", "however_start", "abstract_start")


def sentences(text):
    parts = []
    for para in re.split(r"\n\s*\n|\n", text):
        para = para.strip()
        if para:
            parts += [s for s in SENT_SPLIT.split(para) if s.strip()]
    return parts


def features(text):
    """Shape measures for one text, counted the same way for your writing and for drafts."""
    sents = sentences(text)
    wl = [n for n in (len(WORD.findall(s)) for s in sents) if n > 0]
    words = WORD.findall(text)
    nw = max(len(words), 1)
    if not wl:
        return None
    paras = [p for p in re.split(r"\n\s*\n", text) if p.strip()]
    return {
        "words": len(words),
        "sent_mean": statistics.mean(wl),
        "sent_sd": statistics.pstdev(wl) if len(wl) > 1 else 0.0,
        "short_pct": 100.0 * sum(1 for n in wl if n <= 6) / len(wl),
        "long_pct": 100.0 * sum(1 for n in wl if n >= 28) / len(wl),
        "contr_per100": 100.0 * len(CONTRACTION.findall(text)) / nw,
        "comma_per_sent": text.count(",") / len(wl),
        "question_pct": 100.0 * sum(1 for s in sents if s.rstrip().endswith("?")) / len(sents),
        "exclaim_pct": 100.0 * sum(1 for s in sents if s.rstrip().endswith("!")) / len(sents),
        "semicolon_per100": 100.0 * text.count(";") / nw,
        "you_i_per100": 100.0 * sum(1 for w in words if w.lower() in ("i", "you", "we", "my", "your", "our", "me")) / nw,
        "para_words": nw / max(len(paras), 1),
    }


def rates(text):
    """Structure habits per 1,000 words, plus the raw counts and the word count."""
    words = WORD.findall(text)
    n = len(words)
    if n < 20:
        return None
    sents = [s for s in SENT_SPLIT.split(text) if s.strip()]
    c = {
        "emdash": text.count("\u2014") + len(re.findall(r"\s--\s", text)),
        "endash_spaced": len(re.findall(r"\s\u2013\s", text)),
        "semicolon": text.count(";"),
        "colon": len(re.findall(r":\s", text)),
        "paren": text.count("("),
        "question": text.count("?"),
        "transitions": len(TRANS.findall(text)),
        "contrast_pivot": len(PIVOT.findall(text)),
        "triad": len(TRIAD.findall(text)),
        "bullets": len(BULLET.findall(text)),
        "bold": text.count("**") // 2,
        "however_start": sum(1 for s in sents if re.match(r"\s*However\b", s)),
        "abstract_start": sum(1 for s in sents if re.match(r"\s*(In (today|an era|the (realm|world|age|landscape|context))|By [a-z]+ing\b|With (the|an) (rise|advent|increasing|growing)|As (we|businesses|organizations))", s, re.I)),
        "exclaim": text.count("!"),
    }
    per = {k: 1000.0 * v / n for k, v in c.items()}
    return per, c, n


def pct(vals, q):
    """Linear-interpolated percentile."""
    vals = sorted(vals)
    if not vals:
        return 0.0
    k = (len(vals) - 1) * q
    f, c = math.floor(k), math.ceil(k)
    return vals[f] if f == c else vals[f] + (vals[c] - vals[f]) * (k - f)


def pct_rank(vals, q):
    """Nearest-rank percentile, used for the structure rates."""
    vals = sorted(vals)
    if not vals:
        return 0.0
    return vals[min(len(vals) - 1, int(q * (len(vals) - 1) + 0.5))]


def structure_profile(texts):
    per = collections.defaultdict(list)
    used = 0
    for t in texts:
        w = len(WORD.findall(t))
        if w < 120 or w > 4000:
            continue
        r = rates(t)
        if not r:
            continue
        used += 1
        for k in RATE_KEYS:
            per[k].append(r[0][k])
    prof = {"docs": used}
    for k in RATE_KEYS:
        v = per[k]
        prof[k] = {"p50": pct_rank(v, 0.50), "p90": pct_rank(v, 0.90), "p95": pct_rank(v, 0.95), "p99": pct_rank(v, 0.99),
                   "share_with_any": (sum(1 for x in v if x > 0) / len(v)) if v else 0}
    return prof


# ---------------------------------------------------------------------------
# Reading your own writing
# ---------------------------------------------------------------------------
QUOTE_START = re.compile(
    r"^(on .{5,120}wrote:|-{2,}\s*(original message|forwarded message).*|_{5,}|from:\s.+|sent from my .*|get outlook for .*)$", re.I)
SIG_START = re.compile(r"^(--\s*|thanks[,!.]?|thank you[,!.]?|best[,!.]?|regards[,!.]?|best regards[,!.]?|sincerely[,!.]?|cheers[,!.]?)\s*$", re.I)
DISCLAIM = re.compile(r"(confidential|intended recipient|privileged|disclaimer|unsubscribe)", re.I)


def own_words(text, signoffs=()):
    """Keep only what the writer typed: stop at the first quoted reply, forwarded block or signature."""
    out = []
    sig = [s.lower() for s in signoffs]
    for line in text.replace("\r", "").split("\n"):
        s = line.strip()
        if QUOTE_START.match(s) or s.startswith(">"):
            break
        if out and (SIG_START.match(s) or (sig and s.lower().rstrip(",.") in sig)):
            break
        out.append(s)
    t = re.sub(r"\n{3,}", "\n\n", "\n".join(out).strip())
    return "\n".join(l for l in t.split("\n") if not DISCLAIM.search(l)).strip()


def eml_body(path):
    import email
    from email import policy
    with open(path, "rb") as fh:
        msg = email.message_from_binary_file(fh, policy=policy.default)
    part = msg.get_body(preferencelist=("plain", "html"))
    if part is None:
        return ""
    try:
        body = part.get_content()
    except Exception:
        return ""
    if part.get_content_type() == "text/html":
        body = re.sub(r"(?is)<(script|style).*?</\1>", " ", body)
        body = re.sub(r"(?i)<br\s*/?>|</p>|</div>", "\n", body)
        body = re.sub(r"<[^>]+>", " ", body)
        import html as _html
        body = _html.unescape(body)
    return body


def read_folder(folder, signoffs=()):
    """Yield texts from .txt, .md, .eml and .jsonl files (jsonl: one JSON object per line with a "text" field)."""
    for root, _dirs, files in os.walk(folder):
        for name in sorted(files):
            path = os.path.join(root, name)
            ext = os.path.splitext(name)[1].lower()
            try:
                if ext in (".txt", ".md"):
                    with open(path, encoding="utf-8", errors="replace") as fh:
                        yield fh.read()
                elif ext == ".eml":
                    t = own_words(eml_body(path), signoffs)
                    if t:
                        yield t
                elif ext == ".jsonl":
                    with open(path, encoding="utf-8", errors="replace") as fh:
                        for line in fh:
                            line = line.strip()
                            if not line:
                                continue
                            r = json.loads(line)
                            t = r.get("text") if isinstance(r, dict) else r
                            if isinstance(t, str) and t.strip():
                                yield t
            except Exception as e:
                print("  skipped %s (%s)" % (name, type(e).__name__), file=sys.stderr)


def classify(text):
    """casual vs business, by the writer's own habits in the text: contractions and short sentences."""
    f = features(text)
    if not f:
        return None
    return "casual" if (f["contr_per100"] >= 1.2 or f["sent_mean"] < 11) else "business"


def outside(f, vp):
    return sum(1 for k in LABELS if f[k] < vp[k]["p05"] - 1e-9 or f[k] > vp[k]["p95"] + 1e-9)


def build(writing, documents, profile_path, min_texts, signoffs):
    msgs = [t for t in read_folder(writing, signoffs)] if writing else []
    docs = [t for t in read_folder(documents, signoffs)] if documents else []
    if not msgs and not docs:
        print("BUILD could not run: no .txt, .md, .eml or .jsonl text found in the folders given.")
        return 2
    vocab = collections.Counter()
    feats = {"casual": [], "business": [], "document": []}
    tagged = []
    for t in msgs:
        for w in WORD.findall(t):
            vocab[w.lower()] += 1
        f = features(t)
        if f and f["words"] >= 40:
            c = classify(t)
            feats[c].append(f)
            if f["words"] >= 60:
                tagged.append((c, f))
    for t in docs:
        for w in WORD.findall(t):
            vocab[w.lower()] += 1
        f = features(t)
        if f and f["words"] >= 80:
            feats["document"].append(f)
            tagged.append(("document", f))
    profile = {"tool": "voice-gate", "version": VERSION, "texts": len(msgs), "documents": len(docs),
               "vocab_size": len(vocab), "vocab": {w: c for w, c in vocab.items() if c >= 2}, "voices": {}}
    for v, lst in feats.items():
        if len(lst) < min_texts:
            continue
        prof = {"n": len(lst)}
        for k in LABELS:
            vals = [x[k] for x in lst]
            prof[k] = {q: pct(vals, p) for q, p in (("p05", .05), ("p10", .10), ("p50", .50), ("p90", .90), ("p95", .95))}
        profile["voices"][v] = prof
    by_voice = collections.defaultdict(list)
    for c, f in tagged:
        if c in profile["voices"]:
            by_voice[c].append(outside(f, profile["voices"][c]))
    allv = [x for o in by_voice.values() for x in o]
    profile["shape_allow"] = int(pct(allv, 0.90)) if allv else 3
    profile["shape_allow_by_voice"] = {v: int(pct(o, 0.90)) for v, o in by_voice.items() if o}
    profile["structure"] = structure_profile(msgs + docs)
    os.makedirs(os.path.dirname(os.path.abspath(profile_path)), exist_ok=True)
    with open(profile_path, "w", encoding="utf-8") as fh:
        json.dump(profile, fh)
    print(json.dumps({"profile": profile_path, "texts": len(msgs), "documents": len(docs),
                      "words_used_twice_or_more": len(profile["vocab"]),
                      "voices_built": {v: p["n"] for v, p in profile["voices"].items()},
                      "voices_skipped_too_few_texts": [v for v in feats if v not in profile["voices"]],
                      "structure_docs": profile["structure"]["docs"]}))
    if not profile["voices"]:
        print("NOTE no voice had %d or more texts of 40+ words, so shape checks will be skipped. Add more writing." % min_texts)
    return 0


# ---------------------------------------------------------------------------
# Rebuilding the public structure rates from datasets you download yourself
# ---------------------------------------------------------------------------
def _detok_wikitext(s):
    s = s.replace(" @-@ ", "-").replace(" @,@ ", ",").replace(" @.@ ", ".")
    s = re.sub(r" ([,.;:!?)\]])", r"\1", s)
    s = re.sub(r"([(\[]) ", r"\1", s)
    s = re.sub(r" (n't|'s|'re|'ve|'ll|'d|'m)\b", r"\1", s)
    return s


def se_html_to_text(body):
    """Stack Exchange post HTML to plain prose: code, preformatted blocks and quotations are dropped."""
    import html as _html
    b = re.sub(r"(?is)<(pre|code|blockquote)\b.*?</\1>", " ", body)
    b = re.sub(r"(?i)<li[^>]*>", "\n- ", b)
    b = re.sub(r"(?i)</p>|<br\s*/?>|</h\d>|</li>", "\n\n", b)
    b = re.sub(r"<[^>]+>", " ", b)
    b = _html.unescape(b)
    b = re.sub(r"[ \t]+", " ", b)
    return re.sub(r"\n\s*\n\s*(\n\s*)+", "\n\n", b).strip()


def read_stackexchange(fn, limit, before="2022-11-01"):
    """Questions and answers created before the cutoff date, 40 words or more."""
    import xml.etree.ElementTree as ET
    out = []
    for _ev, el in ET.iterparse(fn, events=("end",)):
        if el.tag != "row":
            continue
        a = el.attrib
        if a.get("PostTypeId") in ("1", "2") and a.get("CreationDate", "9999") < before:
            t = se_html_to_text(a.get("Body", ""))
            if len(WORD.findall(t)) >= 40:
                out.append(t)
                if len(out) >= limit:
                    el.clear()
                    break
        el.clear()
    return out


def read_source(kind, path, limit, column="text", before="2022-11-01"):
    out = []
    if kind == "enron-tar":
        import tarfile
        with tarfile.open(path, "r|gz") as tf:
            for m in tf:
                nm = m.name.lower()
                if not m.isfile() or not any(x in nm for x in ("/_sent_mail/", "/sent/", "/sent_items/")):
                    continue
                raw = tf.extractfile(m).read().decode("latin-1", "ignore")
                body = raw.split("\n\n", 1)[1] if "\n\n" in raw else ""
                if "X-FileName:" in raw[:3000]:
                    tail = raw.split("X-FileName:", 1)[1]
                    if "\n" in tail:
                        body = tail.split("\n", 1)[1]
                out.append(own_words(body))
                if len(out) >= limit:
                    break
    elif kind == "blogs-zip":
        import zipfile
        with zipfile.ZipFile(path) as z:
            for nm in z.namelist():
                if not nm.lower().endswith(".xml"):
                    continue
                for p in re.findall(r"<post>(.*?)</post>", z.read(nm).decode("latin-1", "ignore"), re.S):
                    out.append(re.sub(r"\s+", " ", p).strip())
                    if len(out) >= limit:
                        return out
    elif kind == "parquet":
        import pyarrow.parquet as pq
        for batch in pq.ParquetFile(path).iter_batches(batch_size=2000, columns=[column]):
            for v in batch.column(0).to_pylist():
                out.append(v or "")
                if len(out) >= limit:
                    return out
    elif kind == "wikitext-parquet":
        import pyarrow.parquet as pq
        cur = []
        for batch in pq.ParquetFile(path).iter_batches(batch_size=5000, columns=["text"]):
            for line in batch.column(0).to_pylist():
                if re.match(r"^ = [^=]", line):
                    if cur:
                        out.append(" ".join(cur)); cur = []
                        if len(out) >= limit:
                            return out
                elif line.strip() and not line.startswith(" ="):
                    cur.append(_detok_wikitext(line.strip()))
    elif kind == "stackexchange-xml":
        # PATH is a Posts.xml file or a folder of them, from a Stack Exchange data dump.
        files = [path] if os.path.isfile(path) else sorted(
            os.path.join(r, f) for r, _d, fs in os.walk(path) for f in fs if f.lower() == "posts.xml")
        per_file = max(1, limit // max(1, len(files)))
        for fn in files:
            out += read_stackexchange(fn, per_file, before)
    elif kind == "folder":
        out = list(read_folder(path))[:limit]
    else:
        raise ValueError("unknown source kind " + kind)
    return out


def build_public(sources, out_path, limit, column, merge, before="2022-11-01"):
    data = {"sources": {}, "rate_keys": RATE_KEYS}
    if merge and os.path.exists(out_path):
        with open(out_path, encoding="utf-8") as fh:
            data = json.load(fh)
    for name, kind, path in sources:
        try:
            texts = read_source(kind, path, limit, column, before)
            prof = structure_profile(texts)
            prof["kind"] = kind
            prof["texts_read"] = len(texts)
            if kind == "stackexchange-xml":
                prof["created_before"] = before
            data["sources"][name] = prof
            print(name, "docs used", prof["docs"], flush=True)
        except Exception as e:
            print(name, "ERROR", type(e).__name__, str(e)[:160], flush=True)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1)
    print("wrote", out_path)
    return 0


# ---------------------------------------------------------------------------
# The check
# ---------------------------------------------------------------------------
_ZIPF = None


def zipf(w):
    global _ZIPF
    if _ZIPF is None:
        from wordfreq import zipf_frequency
        _ZIPF = zipf_frequency
    return _ZIPF(w, "en")


def load_known(path):
    if not path or not os.path.exists(path):
        return set()
    with open(path, encoding="utf-8") as fh:
        return {l.strip().lower() for l in fh if l.strip() and not l.lstrip().startswith("#")}


def check(text, voice, prof, pub, known):
    """prof is your personal profile (or None for --public-only); pub is the public structure profile."""
    vocab = prof["vocab"] if prof else {}
    findings = {"hard": [], "words": [], "shape": [], "structure": [], "info": []}
    for rx, label in HARD_PHRASES:
        for m in re.finditer(rx, text, re.I):
            s = max(0, m.start() - 25); e = min(len(text), m.end() + 25)
            findings["hard"].append({"what": label, "near": text[s:e].replace("\n", " ")})

    # Words. Links, email addresses and bare domains are not prose; known terms are never flagged.
    prose = NOT_PROSE.sub(" ", text)
    seen = set()
    never = "you have never used" if prof else "(no personal baseline loaded)"
    for w in WORD.findall(prose):
        lw = w.lower().strip("'-")
        if lw in seen or lw in known:
            continue
        seen.add(lw)
        used = vocab.get(lw, 0)
        if lw in WATCH and used < 3:
            findings["words"].append({"word": lw, "why": "on the AI-tell watch list and you rarely or never use it" if prof else "on the AI-tell watch list"})
        elif used == 0 and len(lw) >= 9:
            z = zipf(lw)
            if z < 3.3:
                findings["words"].append({"word": lw, "why": "long, uncommon word %s (public frequency %.1f)" % (never, z)})

    if re.search(r"\s\u2013\s", text):
        findings["info"].append("spaced en dash used as a dash; many people type these, but it counts as a dash")
    for m in TRIAD_NOTE.finditer(text):
        findings["info"].append("three-item list near: " + m.group(0)[:60])

    f = features(text)
    if f is None:
        return {"error": "no sentences found"}
    sents = sentences(text)

    # Shape against your own ranges.
    if not prof or not prof.get("voices"):
        findings["info"].append("no personal baseline, so the sentence-shape ranges are skipped")
    elif f["words"] < 40:
        findings["info"].append("under 40 words, so the shape checks are skipped")
    else:
        vp = prof["voices"].get(voice)
        if vp is None:
            alt = next(iter(prof["voices"]))
            findings["info"].append("no %s voice in your baseline, checked against %s instead" % (voice, alt))
            vp = prof["voices"][alt]
        for k, label in LABELS.items():
            lo, hi = vp[k]["p05"], vp[k]["p95"]
            v = f[k]
            if v < lo - 1e-9 or v > hi + 1e-9:
                findings["shape"].append({"measure": label, "draft": round(v, 1), "your_usual_range": [round(lo, 1), round(hi, 1)],
                                          "direction": "above" if v > hi else "below"})
    starts = collections.Counter(" ".join(WORD.findall(s)[:2]).lower() for s in sents if WORD.findall(s))
    for k, c in starts.items():
        if c >= 3 and k:
            findings["shape"].append({"measure": "sentences starting with '%s'" % k, "draft": c, "your_usual_range": [0, 2], "direction": "above"})

    # Rhythm.
    run = best = 0
    for s in sents:
        run = run + 1 if (len(WORD.findall(s)) <= 6 and s.rstrip().endswith((".", "!", "?"))) else 0
        best = max(best, run)
    if best >= 4 and f["words"] >= 60:
        findings["hard"].append({"what": "run of %d short sentences in a row (chopped rhythm)" % best, "near": ""})
    if voice == "business" and f["words"] >= 40:
        for s in sents:
            n = len(WORD.findall(s))
            if 0 < n <= 4 and s.rstrip().endswith((".", "!", "?")):
                findings["hard"].append({"what": "stub sentence of %d words, join it to the sentence next to it" % n, "near": s.strip()[:50]})

    # Structure habits against pre-2023 public writing and your own.
    refs = [v for v in pub.get("sources", {}).values() if isinstance(v, dict) and v.get("docs")]
    own = prof.get("structure") if prof else None
    if own and not own.get("docs"):
        own = None
    rr = rates(text)
    if rr and refs:
        per, cnt, nwords = rr
        if nwords < 150:
            findings["info"].append("under 150 words, so the structure-habit checks are skipped")
        else:
            for k in AI_KEYS:
                lim_pub = sum(r[k]["p99"] for r in refs) / len(refs)
                lim = max(lim_pub, own[k]["p99"] if own else 0.0)
                # One of anything is ordinary; a habit shows when it repeats and the rate passes what real writers reached.
                if cnt[k] >= 2 and per[k] > lim:
                    findings["structure"].append({"habit": STRUCT_LABEL[k], "count": cnt[k], "per_1000_words": round(per[k], 1),
                                                  "most_that_pre_2023_writers_or_you_reached": round(lim, 1)})
    findings["structure_baseline"] = ", ".join(n for n, v in pub.get("sources", {}).items() if isinstance(v, dict) and v.get("docs")) + (" and your own writing" if own else "")
    findings["voice_checked_against"] = voice
    allow = (prof.get("shape_allow_by_voice", {}).get(voice, prof.get("shape_allow", 3))) if prof else 3
    findings["pass"] = (not findings["hard"] and not findings["structure"] and len(findings["words"]) <= 2
                        and len(findings["shape"]) <= allow)
    return findings


def print_report(r):
    print("VOICE CHECK against your %s writing: %s" % (r["voice_checked_against"], "PASS" if r["pass"] else "FIX THESE"))
    for h in r["hard"]:
        print("  HARD   %s  ...%s..." % (h["what"], h["near"]) if h["near"] else "  HARD   " + h["what"])
    for w in r["words"]:
        print("  WORD   %s: %s" % (w["word"], w["why"]))
    for s in r["shape"]:
        print("  SHAPE  %s: draft %s, your usual %s to %s" % (s["measure"], s["draft"], s["your_usual_range"][0], s["your_usual_range"][1]))
    for st in r["structure"]:
        print("  STRUCT %s: %s in the draft (%s per 1,000 words); real pre-2023 writing topped out near %s"
              % (st["habit"], st["count"], st["per_1000_words"], st["most_that_pre_2023_writers_or_you_reached"]))
    for i in r["info"]:
        print("  NOTE   " + i)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="voice_gate.py", description="Check a draft against your own writing and pre-2023 public writing.")
    ap.add_argument("--version", action="version", version="voice-gate " + VERSION)
    sub = ap.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("build", help="build your personal baseline from your own writing")
    b.add_argument("--writing", help="folder of your messages and short writing (.txt, .md, .eml, .jsonl)")
    b.add_argument("--documents", help="optional folder of your longer documents, used for the 'document' voice")
    b.add_argument("--profile", default=DEFAULT_PROFILE, help="where to write the baseline (default: baseline/profile.json)")
    b.add_argument("--min-texts", type=int, default=30, help="texts needed before a voice gets shape ranges (default 30)")
    b.add_argument("--signoff", action="append", default=[], help="a line you sign with (your name); text after it is dropped. Repeatable")

    c = sub.add_parser("check", help="check a draft")
    c.add_argument("file", help="draft file, or - for stdin")
    c.add_argument("--voice", choices=["casual", "business", "document"], default="business")
    c.add_argument("--profile", default=DEFAULT_PROFILE, help="your baseline (default: baseline/profile.json)")
    c.add_argument("--public", default=DEFAULT_PUBLIC, help="public structure rates (default: data/public-profile.json)")
    c.add_argument("--known-terms", default=DEFAULT_KNOWN, help="words never flagged by the word check (default: known-terms.txt)")
    c.add_argument("--public-only", action="store_true", help="run without a personal baseline")
    c.add_argument("--json", action="store_true")

    p = sub.add_parser("build-public", help="rebuild public structure rates from datasets you downloaded")
    p.add_argument("--source", nargs=3, action="append", metavar=("NAME", "KIND", "PATH"), required=True,
                   help="KIND is one of: wikitext-parquet, stackexchange-xml, parquet, enron-tar, blogs-zip, folder. Repeatable")
    p.add_argument("--out", default=DEFAULT_PUBLIC)
    p.add_argument("--limit", type=int, default=60000, help="most documents read per source")
    p.add_argument("--column", default="text", help="text column for the parquet kind")
    p.add_argument("--merge", action="store_true", help="add to the existing file instead of replacing it")
    p.add_argument("--before", default="2022-11-01", help="stackexchange-xml: keep posts created before this date (default 2022-11-01)")

    a = ap.parse_args(argv)
    if a.cmd == "build":
        if not a.writing and not a.documents:
            print("BUILD needs --writing, --documents or both.")
            return 2
        return build(a.writing, a.documents, a.profile, a.min_texts, a.signoff)
    if a.cmd == "build-public":
        return build_public(a.source, a.out, a.limit, a.column, a.merge, a.before)

    try:
        import wordfreq  # noqa: F401
    except Exception:
        print("VOICE CHECK could not run: the wordfreq package is missing, so the word check would be skipped. Install it with: pip install wordfreq")
        return 2
    if not os.path.exists(a.public):
        print("VOICE CHECK could not run: public structure rates not found at " + a.public)
        return 2
    prof = None
    if not a.public_only:
        if not os.path.exists(a.profile):
            print("VOICE CHECK could not run: no personal baseline at %s. Run build first, or add --public-only." % a.profile)
            return 2
        with open(a.profile, encoding="utf-8") as fh:
            prof = json.load(fh)
    with open(a.public, encoding="utf-8") as fh:
        pub = json.load(fh)
    if a.file == "-":
        text = sys.stdin.read()
    else:
        with open(a.file, encoding="utf-8") as fh:
            text = fh.read()
    r = check(text, a.voice, prof, pub, load_known(a.known_terms))
    if "error" in r:
        print(r["error"])
        return 2
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
    else:
        print_report(r)
    return 0 if r["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
