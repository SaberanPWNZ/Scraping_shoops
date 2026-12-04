FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    gcc \
    postgresql-client \
    fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

COPY constraints.txt .

# Browsers are the heaviest layer: pin them before requirements so other dependency changes reuse it.
RUN pip install --no-cache-dir -c constraints.txt playwright==1.62.0 "camoufox[geoip]==0.5.9" \
    && playwright install --with-deps --only-shell chromium \
    && playwright install-deps firefox \
    && python -m camoufox fetch \
    && rm -rf /root/.cache/pip /tmp/*

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN rm -f .env .env.*

RUN mkdir -p media

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
