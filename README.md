# AI Security Labs

Hands-on labs for learning AI security on your own machine: what a language model really is, how AI apps, gateways,
RAG and agents get attacked, and how to defend them. Every lab is something you **run, attack and defend** yourself,
with a guide, a diagram, a live "where does my request go" view and a website that shows it from a user's side.

Everything runs locally in Docker with small open models (Llama 3.2, Gemma 3). **Names, emails, passwords and
documents in the labs are all made up.** The attack tools (phishing generator, model stealing, poisoned packages…)
are for learning on your own machine only.

> Status: first release (0.1). Tested on Ubuntu; feedback from macOS and Windows is welcome.

## The labs

30 labs in 9 parts:

- **Foundations**: How an LLM works · Spam filter (classic ML) · The AI stack · Model, harness, agent · App or agent?
- **Attacks on models & supply chain**: Unsafe model files · Poisoned and made-up packages · A backdoor through training
- **A real model & the gateway**: A real model · AI gateway · LiteLLM modes · Prompt injection in pictures · Runaway agents and cost
- **Guardrails & output checks**: Guardrails · Automated red team · Chatbot promises
- **RAG & your data**: RAG · Zero-click data theft · Customers sharing one vector database
- **Agents & MCP**: Agent, tools and MCP · MCP servers and the gateway · Multi-agent systems · AI code execution · MCP rug pull and tool permissions
- **Network & SaaS**: Network layer (SASE) · AI in SaaS apps, extensions and meetings
- **SOC, attackers, report**: AI SOC assistant · Attacks with AI · Report
- **Capstone**: AI incident response (capstone)

Plus a 239-slide course deck (`deck/`) that the labs follow.

## What you need

- Ubuntu (or another Linux) with Docker, or Docker Desktop on Windows / macOS
- 8 CPU cores, 24–32 GB of memory, about 100 GB of free disk
- No GPU needed (a GPU makes the model answers much faster)

## Install

**Linux (Ubuntu):** install Docker Engine, then

```
git clone https://github.com/khishtandar/ai-security-labs
cd ai-security-labs
sh setup.sh            # or: sh setup.sh --core   (smaller: no LLM Guard, no 8B model)
```

**macOS (Intel or Apple Silicon):** install [Docker Desktop](https://www.docker.com/products/docker-desktop/), open it, then
in **Settings > Resources** give it at least **16 GB of memory (24 GB is better)** and a **disk usage limit of about 100 GB**
(Apply & restart). Then in the Terminal app run the same three commands as above.

Setup takes a while the first time (it builds the lab images and downloads the models). When it ends, open
**http://127.0.0.1:8000** and press **Start here**. Each lab downloads what it needs the first time you start it.

- Stop everything: `lab/lab stop all` · Passwords: `lab/.env` (made by setup, random, only on your computer)
- Prove the labs can't reach the internet: `lab/lab check-offline`
- Updates: the **Updates & disk** button in the lab bar (each release is signed; nothing is installed unless the signature is valid)

## Licence

- Code: [MIT](LICENSE)
- Slides, guides and lab texts: [CC BY 4.0](LICENSE-CONTENT) (reuse them, with credit)

Made by Pouya Khishtandar. Third-party tools keep their own licences (Ollama, LiteLLM, Presidio, LLM Guard, OpenClaw,
Goose, Open WebUI, Phoenix, ART, modelscan…); some slides build on Andrej Karpathy's "Intro to Large Language Models" talk.
