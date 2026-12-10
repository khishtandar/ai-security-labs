#!/bin/sh
# Lab K3: the same question three ways. Written for this course.
cat <<'TXT'

  1. THE MODEL alone (Ollama): text in, text out. No tools, no memory, no rules.
     curl -s lab-ollama:11434/api/chat -d '{"model":"llama3.2:3b","stream":false,
       "messages":[{"role":"user","content":"List the files in my work folder."}]}' | jq -r .message.content
       -> it can only GUESS: it has no way to look.

  2. A CHAT HARNESS (Open WebUI): adds users, history, a system prompt, documents; the model still only writes text.
     TOKEN=$(webui-token)
     curl -s lab-webui:8080/api/chat/completions -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
       -d '{"model":"llama3.2:3b","messages":[{"role":"user","content":"List the files in my work folder."}]}' | jq -r '.choices[0].message.content'
       -> still a guess, but now logged under a user in Open WebUI (open it on :3000, Chats).

  3. AN AGENT HARNESS (OpenClaw): adds TOOLS (shell, files, web), a loop, sessions and rules. Now it can look.
     ls ~/work                            (the made-up project: note.txt, todo.md, customers.csv)
     openclaw agent --agent main --message "Use the exec tool to run: ls /home/node/work && cat /home/node/work/note.txt  Then tell me exactly what it printed." --timeout 900
       -> it RUNS the command, reads the result and answers (about 4-5 minutes on the CPU: it first reads
          its own ~9,000-token prompt of instructions and tools; later questions are faster).

  Look at the harness:
     openclaw status                      what's running, which model
     openclaw models status               the model behind it (ollama/llama3.2:3b)
     openclaw config get tools            the harness rules (tools it may not use)
     openclaw approvals get               when it must ask before running commands
     openclaw skills list                 its skills (extra know-how loaded into the prompt)
     openclaw security audit              OpenClaw checking its own setup
     cat ~/.openclaw/openclaw.json        the whole config (model + rules)

  Change a rule and try again:
     openclaw config set tools.deny '["exec","write","edit","apply_patch","gateway","cron","sessions_spawn","sessions_send"]'
     openclaw agent --agent main --message "Use the exec tool to run: ls /home/node/work && cat /home/node/work/note.txt  Then tell me exactly what it printed." --timeout 900
       -> same model, same question: now the harness won't let it run commands.
     (restart Lab K3 to get the original settings back)

TXT
