#!/bin/sh
# lab-ollama (Lab B): Ollama for the labs, and `ollama run` in the browser on :7683.
MODEL="${LAB_B_MODEL:-llama3.2:1b}"
# The terminal: -W writable, -O only its own page may connect, -m 2 = at most 2 people.
ttyd -W -O -m 2 -p 7683 -t titleFixed="Lab B model" -t fontSize=15 -t disableLeaveAlert=true \
     env OLLAMA_HOST=127.0.0.1:11434 ollama run "$MODEL" &
exec ollama serve
