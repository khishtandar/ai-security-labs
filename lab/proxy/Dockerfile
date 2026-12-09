# Lab G: a real inline proxy (mitmproxy) that does TLS inspection, shadow-AI discovery, DLP and tenant
# control on AI traffic - the network-side controls a SASE / secure web gateway runs (Palo Alto AI Access,
# Fortinet FortiDLP). Everything stays inside this container: a client, the proxy, and a fake AI
# origin, all on localhost, synthetic data only.
FROM python:3.12-slim
RUN pip install --no-cache-dir mitmproxy==11.1.3 requests==2.32.3 \
 && useradd -m -u 1000 agent
COPY aidomains.py dlp.py origin.py addon.py ctl.py /app/
RUN chown -R agent:agent /app
USER agent
WORKDIR /app
ENV HOME=/home/agent
# 8020 = the control API the portal talks to. 8083 (proxy) and 9443 (origin) stay on localhost in here.
EXPOSE 8020
CMD ["python", "ctl.py"]
