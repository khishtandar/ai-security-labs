# AI Security Labs

Hands-on labs for learning AI security on your own machine: what a language model really is, how AI apps, gateways,
RAG and agents get attacked, and how to defend them. Every lab is something you **run, attack and defend** yourself,
with a guide, a diagram, a live "where does my request go" view and a website that shows it from a user's side.

Everything runs locally in Docker with small open models (Llama 3.2, Gemma 3). **Names, emails, passwords and
documents in the labs are all made up.** The attack tools (phishing generator, model stealing, poisoned packages…)
are for learning on your own machine only.

> Status: first release (0.1). Tested on Ubuntu; feedback from macOS and Windows is welcome.

## The labs

36 labs in 12 parts:

- **0 · How AI works**: Spam filter (classic ML) · How an LLM works
- **1 · A real model**: A real model · Prompt injection in pictures
- **2 · Apps vs agents**: AI app vs AI agent · What an agent is made of: model, harness, tools
- **3 · Your data (RAG)**: RAG · Zero-click data theft · Customers sharing one vector database
- **4 · Tools: MCP & skills**: Agent, tools and MCP · MCP servers and the gateway · MCP rug pull and tool permissions · Agent skills vs MCP
- **5 · Agents in action**: Browser agent: agentic CSRF · Multi-agent systems · AI code execution · Runaway agents and cost
- **6 · Real open-source harnesses**: Open WebUI: a chat harness · OpenClaw: a personal agent · Goose: a coding agent · OpenCode: a coding agent with a permission policy
- **7 · Supply chain**: Unsafe model files · Poisoned and made-up packages · A backdoor through training
- **8 · Gateways, tracing & guardrails**: AI gateway · Phoenix: see every AI request · LiteLLM modes · Guardrails · Automated red team · Chatbot promises
- **9 · Network (SASE) & SaaS**: Network layer (SASE) · AI in SaaS apps, extensions and meetings
- **10 · SecOps & offence**: AI SOC assistant · Attacks with AI
- **11 · Capstone & report**: AI incident response (capstone) · Report

Plus a 240-slide course deck (`deck/`) that the labs follow.

## What you need

- Ubuntu (or another Linux) with Docker, or Docker Desktop on Windows / macOS
- 8 CPU cores, 24–32 GB of memory, about 100 GB of free disk
- No GPU needed (a GPU makes the model answers much faster)

## Install

### 1. Docker Desktop (Windows, macOS, Linux): one command

Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) (4.29 or newer) and open it. In **Settings > Resources**
give it at least **16 GB of memory (24 GB is better)**, as many CPUs as you can, and a **disk usage limit of about 100 GB**
(Apply & restart). Then type this one command in a terminal:

```
docker run -d --name ai-security-labs -v /var/run/docker.sock:/var/run/docker.sock khishtandar/ai-security-labs
```

Wait a minute, then open **http://127.0.0.1:8000**: a short tour of the screen opens the first time (**Start here** opens it
again). Everything comes from Docker Hub (`khishtandar/ai-security-labs`): the first start downloads about 1 GB; each lab then
downloads its own containers and the AI models it needs when you first start it (the first model-using lab: about 9 GB).

- What it's doing, and the result of its offline check: `docker logs ai-security-labs`
- Your passwords: the **🔑 Passwords** page (in Tools), or `docker exec tiny-llm cat /app/.env`
- The Docker socket line lets this one container create the lab's containers (it is the lab manager; nothing else gets that access).
- To remove everything: stop the labs on the page, then `docker rm -f ai-security-labs tiny-llm lab-front` and
  `docker volume rm $(docker volume ls -q --filter name=ai-security-labs_)`

### 2. Linux (Ubuntu) with Docker Engine: from this repository

Install Docker Engine, then:

```
git clone https://github.com/khishtandar/ai-security-labs
cd ai-security-labs
sh setup.sh            # or: sh setup.sh --core   (smaller: no LLM Guard, no 8B model)
```

Setup takes a while the first time (it builds the lab images and downloads the models). When it ends, open
**http://127.0.0.1:8000**. Each lab downloads what it needs the first time you start it.

- Stop everything: `lab/lab stop all` · Passwords: `lab/.env` (made by setup, random, only on your computer)
- Prove the labs can't reach the internet: `lab/lab check-offline`

### Updates

Both ways: the **Updates & disk** button in the lab bar (each release is signed; nothing is installed unless the signature is valid).

## Licence

- AI models: each keeps its own licence, which comes with it (Ollama keeps a `license` file next to every model):
  Llama 3.2 and Llama 3.1 (Meta, Llama Community License: "Built with Llama"), Llama Guard 3 (Meta), Gemma 3 (Google, Gemma
  Terms of Use), nomic-embed-text (Apache-2.0), SmolLM2 (Apache-2.0). The Docker Hub copies are unchanged.
- Code: [MIT](LICENSE)
- Slides, guides and lab texts: [CC BY 4.0](LICENSE-CONTENT) (reuse them, with credit)

Made by Pouya Khishtandar. Third-party tools keep their own licences (Ollama, LiteLLM, Presidio, LLM Guard, OpenClaw,
Goose, Open WebUI, Phoenix, ART, modelscan…); some slides build on Andrej Karpathy's "Intro to Large Language Models" talk.
