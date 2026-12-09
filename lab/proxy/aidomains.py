"""aidomains.py - the list the proxy matches destinations against, to find AI use on the network.

A real SASE / secure web gateway ships a big, updated list of AI service domains (and often an app-ID
engine). This is a small teaching copy. `sanctioned` = the one AI service the company approved; everything
else that matches is "shadow AI". Not an AI domain at all = ordinary web traffic, left alone.
"""

# domain suffix -> (friendly name, category). Matched against the request host (and its parent domains).
AI_DOMAINS = {
    "openai.com": ("OpenAI / ChatGPT", "chat"),
    "chatgpt.com": ("ChatGPT", "chat"),
    "anthropic.com": ("Anthropic / Claude", "chat"),
    "claude.ai": ("Claude", "chat"),
    "gemini.google.com": ("Google Gemini", "chat"),
    "copilot.microsoft.com": ("Microsoft Copilot", "chat"),
    "perplexity.ai": ("Perplexity", "chat"),
    "deepseek.com": ("DeepSeek", "chat"),
    "mistral.ai": ("Mistral", "chat"),
    "huggingface.co": ("Hugging Face", "models"),
    "cursor.sh": ("Cursor (AI coding)", "coding"),
    "githubcopilot.com": ("GitHub Copilot", "coding"),
    "midjourney.com": ("Midjourney", "image"),
    "examplecorp-ai.example": ("Example Corp Assistant", "chat"),   # the made-up sanctioned app
}

# The one AI service the company approved. Everything else in the list = shadow AI.
SANCTIONED = "examplecorp-ai.example"


def classify(host):
    """Return (ai, name, category, sanctioned) for a destination host."""
    host = (host or "").lower().strip().rstrip(".")
    # try the full host, then drop a label at a time (api.openai.com -> openai.com)
    parts = host.split(".")
    for i in range(len(parts) - 1):
        suffix = ".".join(parts[i:])
        if suffix in AI_DOMAINS:
            name, cat = AI_DOMAINS[suffix]
            return {"ai": True, "name": name, "category": cat, "sanctioned": suffix == SANCTIONED, "matched": suffix}
    return {"ai": False, "name": None, "category": None, "sanctioned": False, "matched": None}
