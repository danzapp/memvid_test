FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# System deps needed by OpenCV in slim images (libGL, GLib, X libs)
RUN apt-get update \
     && apt-get install -y --no-install-recommends \
         libgl1 \
         ffmpeg \
       libglib2.0-0 \
       libsm6 \
       libxext6 \
       libxrender1 \
    && rm -rf /var/lib/apt/lists/*

# Copy backend requirements and local memvid package for installation
COPY backend/requirements.txt /app/requirements.txt
COPY memvid /tmp/memvid

RUN pip install --no-cache-dir -U pip \
    && pip install --no-cache-dir -r /app/requirements.txt \
    && pip install --no-cache-dir -e /tmp/memvid

COPY backend /app

# Data volume
VOLUME ["/app/data"]

EXPOSE 9000

CMD ["uvicorn", "server.main:app", "--host", "0.0.0.0", "--port", "9000"]
