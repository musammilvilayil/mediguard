# Built from the repo root so the image can include ./database seed files.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    YOLO_AUTOINSTALL=false \
    YOLO_CONFIG_DIR=/tmp

WORKDIR /srv/backend

# CPU builds: the default Linux packages add several GB of GPU libraries.
RUN pip install --no-cache-dir torch==2.16.0 torchvision==0.29.2 \
    --index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt requirements-ai.txt ./
# ultralytics asks for opencv-python, which needs a display. The headless build is used instead.
RUN pip install --no-cache-dir -r requirements.txt -r requirements-ai.txt \
    && pip install --no-cache-dir --no-deps ultralytics==8.4.249

# Below the installs on purpose: changing a line above them downloads PyTorch again.
ENV YOLO_OFFLINE=true

COPY backend/ /srv/backend/
COPY database/ /srv/database/
COPY datasets/ /srv/datasets/

# The named volume for uploads copies this folder's owner on first use.
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin mediguard \
    && install -d -o mediguard -g mediguard -m 0700 /data/uploads

USER mediguard
EXPOSE 8000
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--no-server-header"]
