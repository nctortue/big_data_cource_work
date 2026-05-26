ARG BASE_IMAGE=apache/airflow:2.9.3-python3.8
FROM ${BASE_IMAGE} AS airflow
USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends default-jre curl procps \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*
USER airflow
COPY requirements.txt /requirements.txt
RUN pip install --no-cache-dir -r /requirements.txt

FROM apache/spark:3.5.1-python3 AS spark
USER root
ENV PYSPARK_PYTHON=/usr/bin/python3
