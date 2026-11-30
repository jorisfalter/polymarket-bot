# Polymarket Insider Detector
FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Hyperliquid SDK without its deps: it pins eth-account<0.14 / eth-utils<6, which would
# downgrade py-clob-client's. Signatures verified identical with the newer libs (2026-11-30).
RUN pip install --no-cache-dir --no-deps hyperliquid-python-sdk==0.24.0 && pip install --no-cache-dir msgpack websocket-client

# Copy application
COPY backend/ ./backend/
COPY frontend/ ./frontend/
COPY animation-showcase.html .
COPY docs/ ./docs/

# Expose port
EXPOSE 8000

# Run the application
CMD ["python", "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]

