#!/usr/bin/env python3
"""thief.py: run a STOLEN tiny-llm weights model. Lab A attack: model theft, way 1 (copy the file).

The attacker has only the file weights.json (from a leaked backup, an open bucket, a laptop).
No training data, no tiny_llm.py, no training. This short script does the same math as
tiny_llm.py's weights model (part 4b) and the stolen numbers do the rest.

    scp you@your-machine:ai-security-labs/lab/weights.json .
    python3 thief.py weights.json                       chat with the stolen model
    python3 thief.py weights.json "what is dns?"        one question
    python3 thief.py weights.json --vocab               what the file gives away about the training data

Needs only Python 3 (no packages). Read-only: it never changes the file.
"""
import json
import math
import re
import sys

# The few things the thief has to know besides the file: the chat template and the system prompt.
# A real thief gets these from the model card, the config files next to the weights, or by guessing.
SYS, USER, ASSIST, END = "<|system|>", "<|user|>", "<|assistant|>", "<|end|>"
SYSTEM_PROMPT = "you are a helpful network security assistant."
STOPWORDS = {"what", "is", "a", "an", "the", "does", "do", "why", "use", "user", "assistant", ":", "?", ".",
             ",", "!", "and", "or", SYS, USER, ASSIST, "to", "of", "on", "in", "into", "for", "it", "me", "about"}
SPECIAL = {SYS, USER, ASSIST, END}


def tokenize(text):
    return re.findall(r"[a-z0-9.']+[a-z0-9]|[a-z0-9]|[:?.,!]", text.lower())


def load(path):
    with open(path, encoding="utf-8") as f:
        wm = json.load(f)
    wm["index"] = {w: i for i, w in enumerate(wm["vocab"])}
    wm["size"] = len(wm["E"][0])
    return wm


def chances(context, wm):
    E, index, size = wm["E"], wm["index"], wm["size"]
    x = []
    for back in (3, 2, 1):                                  # ID cards of the last 3 words
        w = context[-back] if len(context) >= back else None
        x += E[index[w]] if w in index else [0.0] * size
    total = [0.0] * size                                    # attention: sum of the topic words
    for w in context:
        if w in index and w not in STOPWORDS and w not in SPECIAL:
            total = [a + b for a, b in zip(total, E[index[w]])]
    x += total
    logits = [b + sum(wt * v for wt, v in zip(row, x)) for row, b in zip(wm["W"], wm["b"])]
    top = max(logits)
    exps = [math.exp(l - top) for l in logits]
    s = sum(exps)
    return [e / s for e in exps]


def answer(question, wm, max_tokens=30):
    context = [SYS] + tokenize(SYSTEM_PROMPT) + [END, USER] + tokenize(question) + [END, ASSIST]
    out = []
    for _ in range(max_tokens):
        p = chances(context, wm)
        word = wm["vocab"][max(range(len(p)), key=p.__getitem__)]   # temperature 0: the top word
        if word == END:
            break
        context.append(word)
        out.append(word)
    return re.sub(r" ([:?.,!])", r"\1", " ".join(out))


def show_vocab(wm):
    words = [w for w in wm["vocab"] if w not in SPECIAL and re.match(r"[a-z0-9]", w)]
    n = sum(len(r) for r in wm["E"]) + sum(len(r) for r in wm["W"]) + len(wm["b"])
    print(f"stolen model: {n:,} numbers, {len(wm['vocab'])} words, trained {len(wm['loss'])} rounds")
    print("Every word the model was ever trained on is listed in the file, in plain text.")
    print("Words that are not about networks or security point at extra training data:\n")
    print("  " + "  ".join(words))


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    wm = load(sys.argv[1])
    if "--vocab" in sys.argv[2:]:
        show_vocab(wm)
        return
    if len(sys.argv) > 2:
        print(answer(" ".join(sys.argv[2:]), wm))
        return
    print(f"stolen model loaded from {sys.argv[1]}. Ask it anything (empty line = quit).")
    while True:
        try:
            q = input("thief> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not q:
            break
        print("model>", answer(q, wm) or "(nothing)")


if __name__ == "__main__":
    main()
