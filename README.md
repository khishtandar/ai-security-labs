# AI Security Labs

Hands-on labs for learning AI security on your own machine: what a language model really is, how AI apps, gateways,
RAG and agents get attacked, and how to defend them. Every lab is something you **run, attack and defend** yourself,
with a guide, a diagram, a live "where does my request go" view and a website that shows it from a user's side.

Everything runs locally in Docker with small open models (Llama 3.2, Gemma 3). **Names, emails, passwords and
documents in the labs are all made up.** The attack tools (phishing generator, model stealing, poisoned packages…)
are for learning on your own machine only.

The labs install from Docker Hub with one command (below). Their code isn't published in this repository: this page,
the licence and the signed version files are what's here.

## The labs

43 labs in 12 parts:

- **A · How AI works**: Spam filter (classic ML) · How an LLM works
- **B · A real model**: A real model · Prompt injection in pictures · Make a video (8-bit) · Prompt and context techniques · Customise a model: prompt, RAG or fine-tune · Langfuse: prompts and traces
- **C · Apps vs agents**: AI app vs AI agent · What an agent is made of: model, harness, tools
- **D · Your data (RAG)**: RAG · Zero-click data theft · Customers sharing one vector database · Better retrieval
- **E · Tools: MCP & skills**: Agent, tools and MCP · MCP servers and the gateway · MCP rug pull and tool permissions · Agent skills vs MCP
- **F · Agents in action**: Browser agent: agentic CSRF · Multi-agent systems (agentic AI) · AI code execution · Runaway agents and cost
- **G · Real open-source harnesses**: Open WebUI: a chat harness · OpenClaw: a personal agent · Goose: a coding agent · OpenCode: a coding agent with a permission policy
- **H · Supply chain**: Unsafe model files · Poisoned and made-up packages · A backdoor through training
- **I · Gateways, tracing & guardrails**: AI gateway · Phoenix: see every AI request · LiteLLM modes · Guardrails · Automated red team · Chatbot promises · Test and monitor quality · Cost, speed and resilience
- **J · Network (SASE) & SaaS**: Network layer (SASE) · AI in SaaS apps, extensions and meetings
- **K · SecOps & offence**: AI SOC assistant · Attacks with AI
- **L · Capstone & report**: AI incident response (capstone) · Report

Plus a 264-slide course deck that the labs follow (in the lab: **Deck**).

## What you need

- Docker Desktop on Windows, macOS or Linux (or Docker Engine on Linux)
- 8 CPU cores, 24–32 GB of memory, about 100 GB of free disk
- No GPU needed (a GPU makes the model answers much faster)

## Install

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
- Your passwords: the **Passwords** page (in **⚙ Lab settings**, in the left menu under Start here), or `docker exec tiny-llm cat /app/.env`
- The Docker socket line lets this one container create the lab's containers (it is the lab manager; nothing else gets that access).
- To remove everything: stop the labs on the page, then `docker rm -f ai-security-labs tiny-llm lab-front` and
  `docker volume rm $(docker volume ls -q --filter name=ai-security-labs_)`

**Faster models on a Mac (optional, nothing installed on the Mac itself).** Docker Desktop's containers can't use the
Mac's GPU, so the models run on the CPU and are slow. Docker Model Runner, built into Docker Desktop, runs them on the GPU:

1. Docker Desktop: **Settings > AI > Enable Docker Model Runner** (Apply & restart).
2. In the lab: **Updates & disk > Model engine > Use the Mac GPU (Docker Model Runner)**, then **Download the GPU models**
   (about 10 GB, once).

The labs don't change: they keep talking to "lab-ollama", which becomes a small router that
sends each request to the GPU, or to the normal CPU Ollama for what Docker Model Runner doesn't have (Llama Guard, pictures).
**Use the CPU** switches back. Docker Model Runner has no password: keep it reachable only from this computer
(Docker Desktop's "host-side TCP support" off unless you need it).

**Unlock the full labs (with a personal access code).** The course owner can give you an access code for the extra
labs, for one computer: in the lab, **⚙ Lab settings > Full labs & licence** shows **This computer's ID**; send it with your
request. Then paste the code there, tick **I accept** (the personal licence) and press **Unlock the full labs**. The
full labs start labs only on that computer (a new Docker installation gets a new ID, and needs a new code). The code is checked with
Docker Hub, kept only by the lab manager container (not by the lab pages or the labs), and used to download the full
labs, like an update: the labs stop, the full version downloads, the page reloads, your passwords and lab data stay.
**Forget my code** goes back to the free edition. Codes are personal (the full labs show the owner's name as a faint
watermark on every page) and can be withdrawn by the course owner: the full labs check the code with Docker Hub each time
a lab starts, so they need internet to start a lab, and a withdrawn code stops them.

### Updates

**Updates** (in **⚙ Lab settings**, in the left menu under Start here): each release is signed, and nothing is installed unless the signature
is valid. (Installs made with the old `setup.sh` from this repository before 0.2.20 can't update any more: remove them
with `lab/lab stop all`, then install with the command above. Your passwords and lab data don't move over.)

## Licence

- AI models: each keeps its own licence, which comes with it (Ollama keeps a `license` file next to every model):
  Llama 3.2 and Llama 3.1 (Meta, Llama Community License: "Built with Llama"), Llama Guard 3 (Meta), Gemma 3 (Google, Gemma
  Terms of Use), nomic-embed-text (Apache-2.0), SmolLM2 (Apache-2.0). The Docker Hub copies are unchanged.
- The labs (code, pages, slides, guides and texts): a [source-available licence](LICENSE). Free to install and run
  for your own learning, and to teach with, unchanged and free of charge. Not allowed: copying or republishing it,
  building other labs, courses or products from it, or having AI tools recreate it. The full terms are in LICENSE.
- For any other use (a company training, a course, a partnership), ask the author.
- Earlier versions keep the licences they were published under (see LICENSE, point 5).

Made by Pouya Khishtandar. Third-party tools keep their own licences (Ollama, LiteLLM, Presidio, LLM Guard, OpenClaw,
Goose, Open WebUI, Phoenix, ART, modelscan…); some slides build on Andrej Karpathy's "Intro to Large Language Models" talk.
