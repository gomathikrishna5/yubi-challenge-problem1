FROM python:3.12.3-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV PYTHONPATH=/app/src PYTHONHASHSEED=0 PYTHONUNBUFFERED=1
# Runs tests, then pricing demo + benchmark on the sample data (~1 min).
CMD ["python", "-m", "bondengine.cli", "all", "-n", "5000"]
