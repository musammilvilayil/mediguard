# Built from the repo root so the image can include ./database seed files.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /srv/backend

COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ /srv/backend/
COPY database/ /srv/database/

# The named volume for uploads copies this folder's owner on first use.
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin mediguard \
    && install -d -o mediguard -g mediguard -m 0700 /data/uploads

USER mediguard
EXPOSE 8000
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
