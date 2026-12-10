# lab-control: the lab manager (start / stop / download / update the labs). See lab_control.py.
FROM python:3.12-alpine
WORKDIR /app
COPY lab_control.py ed25519_verify.py /app/
CMD ["python", "/app/lab_control.py"]
