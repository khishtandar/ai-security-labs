# Lab A3: unsafe model files. A model saved as a Python pickle can run code the moment it is loaded; this
# lab shows that, then catches it with the real scanner (modelscan, from Protect AI - the engine behind
# Palo Alto Prisma AIRS Model Security), plus picklescan (what Hugging Face runs) and fickling (Trail of Bits: the
# attacker's injection tool AND a third scanner). Everything stays in the container; all data is made up.
FROM python:3.12-slim
RUN pip install --no-cache-dir modelscan==0.8.8 picklescan==1.0.5 fickling==0.1.13 scikit-learn==1.5.2 safetensors==0.4.5 numpy==2.1.3 \
 && useradd -m -u 1000 agent
COPY mkmodels.py ctl.py review_app.py /app/
RUN chown -R agent:agent /app
USER agent
WORKDIR /app
ENV HOME=/home/agent LAB_MODELS_DIR=/home/agent/models
EXPOSE 8030
CMD ["python", "ctl.py"]
