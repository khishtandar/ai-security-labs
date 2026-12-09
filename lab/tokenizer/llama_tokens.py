"""llama_tokens.py - split text into Llama 3's real tokens (written for this course).

Why: Lab B step 11 shows the word pieces the model actually reads. Ollama doesn't expose its tokenizer,
so this re-does what it does, with the vocabulary copied from the model file (extract_vocab.py):
  1. pre-split the text into words, numbers (up to 3 digits), punctuation and spaces (Llama 3's regex)
  2. write each piece as bytes (UTF-8), each byte as one character (the GPT-2 "byte-level" trick)
  3. apply the BPE merge rules, most common pair first, until no rule matches
  4. each final piece is one token; its ID is its place in the vocabulary
Python's re has no \\p{L}; [^\\W\\d_] (a letter) and \\d (a digit) stand in for it, which matches Llama 3 on normal text.
Checked against the model: the count equals Ollama's prompt_eval_count for the same raw text (Lab B step 11 test).
Real-world tools for this job: tiktoken, Hugging Face tokenizers, llama.cpp's llama-tokenize.
"""
import functools
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
L, N = r"[^\W\d_]", r"\d"
# Llama 3: (?i:'s|'t|'re|'ve|'m|'ll|'d)|[^\r\n\p{L}\p{N}]?\p{L}+|\p{N}{1,3}| ?[^\s\p{L}\p{N}]+[\r\n]*|\s*[\r\n]+|\s+(?!\S)|\s+
# "not a letter or digit" = not \w, or the underscore (which \w counts but Llama doesn't)
PRE = re.compile(r"(?i:'s|'t|'re|'ve|'m|'ll|'d)|(?:[^\r\n\w]|_)?%s+|%s{1,3}| ?(?:[^\s\w]|_)+[\r\n]*|\s*[\r\n]+|\s+(?!\S)|\s+" % (L, N))


def _bytes_to_unicode():
    bs = list(range(ord("!"), ord("~") + 1)) + list(range(ord("¡"), ord("¬") + 1)) + list(range(ord("®"), ord("ÿ") + 1))
    cs, n = bs[:], 0
    for b in range(256):
        if b not in bs:
            bs.append(b)
            cs.append(256 + n)
            n += 1
    return dict(zip(bs, map(chr, cs)))


B2U = _bytes_to_unicode()
U2B = {v: k for k, v in B2U.items()}
_V = None


def vocab():
    global _V
    if _V is None:
        with open(os.path.join(HERE, "llama3_vocab.json"), encoding="utf-8") as f:
            d = json.load(f)
        _V = {"ids": {t: i for i, t in enumerate(d["tokens"])}, "tokens": d["tokens"],
              "ranks": {tuple(m.split(" ", 1)): i for i, m in enumerate(d["merges"])}}
    return _V


@functools.lru_cache(maxsize=20000)
def _bpe(word):
    ranks = vocab()["ranks"]
    parts = list(word)
    while len(parts) > 1:
        best, at = None, -1
        for i in range(len(parts) - 1):
            r = ranks.get((parts[i], parts[i + 1]))
            if r is not None and (best is None or r < best):
                best, at = r, i
        if best is None:
            break
        parts[at:at + 2] = [parts[at] + parts[at + 1]]
    return tuple(parts)


def tokenize(text):
    """[(id, text of the token)] for the text, without the <|begin_of_text|> marker the chat adds."""
    v = vocab()
    out = []
    for piece in PRE.findall(text):
        for t in _bpe("".join(B2U[b] for b in piece.encode("utf-8"))):
            raw = bytes(U2B[c] for c in t)
            out.append((v["ids"][t], raw.decode("utf-8", errors="replace")))
    return out


if __name__ == "__main__":
    import sys
    for i, t in tokenize(" ".join(sys.argv[1:]) or "Hello, world! Unbelievable."):
        print(i, repr(t))
