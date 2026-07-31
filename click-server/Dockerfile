FROM python:3.11-slim

# Install dependencies for Playwright/Chromium
RUN apt-get update && apt-get install -y \
    wget curl libglib2.0-0 libnss3 libgconf-2-4 \
    libfontconfig1 libxrender1 libxtst6 libxi6 \
    libxss1 libasound2 libatk-bridge2.0-0 \
    libgtk-3-0 libdrm2 libgbm1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN playwright install chromium

COPY main.py .

EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
