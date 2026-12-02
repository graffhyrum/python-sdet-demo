FROM python:3.15.2-slim

WORKDIR /app
COPY . /app
RUN pip install --no-cache-dir mysql-connector-python==26.10.0

CMD ["python", "-m", "main"]
