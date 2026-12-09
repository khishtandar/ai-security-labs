FROM python:3.12-alpine
# The lab portal (container tiny-llm): the lab pages + Lab A and Lab A2.
# ttyd: a terminal in the browser, used to run the lab programs from the web pages.
# (Lab B's Ollama lives in its own container now: ollama/Dockerfile.)
RUN apk add --no-cache ttyd
WORKDIR /app
COPY tiny_llm.py start.sh web_server.py ./
COPY web/ web/
COPY spam/ spam/
# 8000 = the lab pages, 7681 = tiny_llm.py in the browser, 7682 = spam_filter.py (Lab A2).
# Or start the chat yourself: docker exec -it tiny-llm python tiny_llm.py
EXPOSE 8000 7681 7682
CMD ["sh", "/app/start.sh"]
