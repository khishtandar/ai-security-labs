"""extract_vocab.py - copy Llama 3's token list and merge rules out of the model file (written for this course).

Why: Ollama has no "show me the tokens" API, so Lab B step 11 splits text itself, with the SAME vocabulary the
model uses. The vocabulary is inside the GGUF model file (the format Ollama and llama.cpp use) as metadata:
  tokenizer.ggml.tokens  - 128,256 token strings (the token's ID is its place in this list)
  tokenizer.ggml.merges  - the BPE merge rules, most common pair first
This reads only that metadata (no weights) with the standard library and writes llama3_vocab.json.
Real-world tool for the same job: Hugging Face `tokenizers` / `tiktoken`, or llama.cpp's llama-tokenize.

Run once (the model file is in the lab-ollama volume):
  docker run --rm -v tiny-llm_ollama-models:/models:ro -v "$PWD/tokenizer":/out lab-py:dev \
    python /out/extract_vocab.py /models/blobs/sha256-74701a8c... /out/llama3_vocab.json
"""
import json
import struct
import sys

# GGUF value types -> struct format (strings and arrays handled separately)
FMT = {0: "B", 1: "b", 2: "H", 3: "h", 4: "I", 5: "i", 6: "f", 7: "?", 10: "Q", 11: "q", 12: "d"}


def read(f, fmt):
    return struct.unpack("<" + fmt, f.read(struct.calcsize("<" + fmt)))[0]


def string(f):
    return f.read(read(f, "Q")).decode("utf-8", errors="replace")


def value(f, t, keep):
    if t == 8:
        return string(f)
    if t == 9:
        et, n = read(f, "I"), read(f, "Q")
        if not keep:                       # skip arrays we don't need (token scores, types...)
            for _ in range(n):
                value(f, et, False)
            return None
        return [value(f, et, True) for _ in range(n)]
    return read(f, FMT[t])


def main(src, dst):
    want = {"tokenizer.ggml.tokens", "tokenizer.ggml.merges", "tokenizer.ggml.pre", "tokenizer.ggml.bos_token_id", "general.name"}
    out = {}
    with open(src, "rb") as f:
        assert f.read(4) == b"GGUF", "not a GGUF file"
        version, _tensors, kvs = read(f, "I"), read(f, "Q"), read(f, "Q")
        for _ in range(kvs):
            key = string(f)
            v = value(f, read(f, "I"), key in want)
            if key in want:
                out[key.split(".")[-1]] = v
    with open(dst, "w") as f:
        json.dump(out, f, ensure_ascii=False)
    print("GGUF v%d, %s: %d tokens, %d merges, pre-tokenizer %s" % (version, out.get("name"), len(out["tokens"]), len(out["merges"]), out.get("pre")))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
