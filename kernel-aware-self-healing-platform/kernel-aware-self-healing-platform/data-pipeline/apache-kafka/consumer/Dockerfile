FROM python:3.12-slim

WORKDIR /app

COPY data-pipeline/apache-kafka/consumer/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY data-pipeline/apache-kafka/consumer/ebpf_consumer.py ./ebpf_consumer.py
# Use the existing backend schema as the authoritative validator.  The
# consumer never imports the backend application or creates another storage
# path; this copy only makes the shared contract available in the image.
COPY backend/app/schemas /app/schemas

ENV PYTHONUNBUFFERED=1
CMD ["python", "ebpf_consumer.py"]
