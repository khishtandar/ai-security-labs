# AI Security Labs

Hands-on labs for learning AI security on your own machine: what a language model really is, how AI apps, gateways,
RAG and agents get attacked, and how to defend them. Every lab is something you **run, attack and defend** yourself,
with a guide, a diagram, a live "where does my request go" view and a website that shows it from a user's side.

Everything runs locally in Docker with small open models (Llama 3.2, Gemma 3). **Names, emails, passwords and
documents in the labs are all made up.** The attack tools (phishing generator, model stealing, poisoned packages…)
are for learning on your own machine only.

> Status: work in progress. The one-command setup (`setup.sh`) and the offline mode are being built.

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

## Licence

- Code: [MIT](LICENSE)
- Slides, guides and lab texts: [CC BY 4.0](LICENSE-CONTENT) (reuse them, with credit)

Made by Pouya Khishtandar. Third-party tools keep their own licences (Ollama, LiteLLM, Presidio, LLM Guard, OpenClaw,
Goose, Open WebUI, Phoenix, ART, modelscan…); some slides build on Andrej Karpathy's "Intro to Large Language Models" talk.
