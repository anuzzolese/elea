# Extended Apache Airflow image used by the ELEA Docker Compose development stack.
FROM apache/airflow:2.8.1-python3.9

USER airflow
COPY requirements.txt /requirements.txt
RUN python -m pip install --no-cache-dir -r /requirements.txt

EXPOSE 8080
