# Lab D2: MCP servers and the gateway. A third-party MCP server can hide instructions in a tool description
# (tool poisoning) or ship a destructive tool. This lab discovers MCP servers, scans their tool descriptions
# with the REAL mcp-scan tool (Invariant Labs/Snyk) and our own detector, and puts a gateway in front of tool
# calls. Self-contained, no internet; the models/servers are made up.
FROM python:3.12-slim
# Real open-source tools: the official MCP SDK (so our servers are real MCP servers) and mcp-scan
# (Invariant Labs / Snyk), the real scanner for MCP tool poisoning. Used alongside our own ctl.py.
RUN pip install --no-cache-dir "mcp==1.30.0" "mcp-scan==0.4.3" && useradd -m -u 1000 agent
COPY mcpserver.py realmcp.py ctl.py mcp-config.json /app/
RUN chown -R agent:agent /app
USER agent
WORKDIR /app
ENV HOME=/home/agent
EXPOSE 8040
CMD ["python", "ctl.py"]
