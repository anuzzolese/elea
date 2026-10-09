FROM python:3.11-slim

WORKDIR /app

# PyRML is installed from Git, so git is required only at image-build time.
RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

COPY ./src .
RUN pip install --no-cache-dir -r requirements.txt

EXPOSE 8000 8765

CMD ["python", "main.py"]
