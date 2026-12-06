FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-ara tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/*
RUN useradd -m -u 1000 user
USER user
ENV PATH=/home/user/.local/bin:$PATH \
    PYTHONPATH=/home/user/app/src:/home/user/app \
    RCA_PREFER_ML=0 \
    RCA_READ_ONLY=1 \
    RCA_DATA_DIR=/home/user/data
WORKDIR /home/user/app
COPY --chown=user deploy-requirements.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=user src ./src
COPY --chown=user space_main.py .
EXPOSE 10000
CMD ["sh", "-c", "python -m uvicorn space_main:app --host 0.0.0.0 --port ${PORT:-10000}"]
