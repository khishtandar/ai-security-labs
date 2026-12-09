#!/bin/sh
# The jobs of the lab portal (container tiny-llm):
#  1. a web terminal that runs ONLY tiny_llm.py (no shell): http://<vm>:7681
#     -W writable, -O only its own page may connect, -m 3 = at most 3 people
#  2. Lab A2 spam_filter.py the same way: http://<vm>:7682
#  3. the lab pages (pick a lab at the top), the door to the model (Lab B, container lab-ollama)
#     and to the Start / Stop buttons (container lab-control): http://<vm>:8000
ttyd -W -O -m 3 -p 7681 -w /app -t titleFixed="tiny-llm" -t fontSize=15 -t disableLeaveAlert=true \
     python /app/tiny_llm.py &
ttyd -W -O -m 3 -p 7682 -w /app/spam -t titleFixed="spam_filter" -t fontSize=15 -t disableLeaveAlert=true \
     python /app/spam/spam_filter.py &
exec python /app/web_server.py
