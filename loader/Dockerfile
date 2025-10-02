FROM python:3.11-slim
WORKDIR /app
COPY load_data.py .
RUN pip install psycopg2-binary pandas
CMD ["python", "load_data.py"]
