# lab-art: Lab A2 part 2, the real tool. The Adversarial Robustness Toolbox (ART) + scikit-learn.
# Debian-based (python:3.12-slim) because scikit-learn has no ready-made package for Alpine.
FROM python:3.12-slim
RUN pip install --no-cache-dir adversarial-robustness-toolbox==1.20.1 scikit-learn numpy packaging
COPY art_lab.py /art/art_lab.py
WORKDIR /art
# 8002 = the service the A2 page uses (only on the lab's Docker network, not published).
# Or: docker exec -it lab-art python art_lab.py 0.75
CMD ["python", "/art/art_lab.py", "--serve", "8002"]
