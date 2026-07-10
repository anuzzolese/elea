FROM python:3.11-slim


COPY ./src .
RUN pip install --no-cache-dir -r requirements.txt

EXPOSE 6000

CMD ["python", "app.py"]