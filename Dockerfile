FROM python:3.12-slim

WORKDIR /srv

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz0b \
    libcairo2 libffi8 fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY run.py gunicorn.conf.py ./
# Read by app/release_notes.py for the dashboard's What's new widget.
COPY RELEASE_NOTES.md ./

ENV FLASK_APP=run.py \
    PYTHONUNBUFFERED=1 \
    TSP_DATA_DIR=/data \
    TSP_UPLOAD_DIR=/data/uploads

RUN mkdir -p /data/uploads

EXPOSE 8000

# Its settings are in gunicorn.conf.py.
CMD ["gunicorn", "run:app"]
