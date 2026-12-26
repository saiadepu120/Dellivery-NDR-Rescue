FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV HOST=0.0.0.0 PORT=8000 DB_PATH=/tmp/ndr.db
RUN useradd --create-home app
USER app
EXPOSE 8000
CMD ["python", "run.py"]
