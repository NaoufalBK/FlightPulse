FROM apache/airflow:2.10.4

COPY requirements.txt /tmp/flightpulse-deps/requirements.txt
COPY pipeline/requirements.txt /tmp/flightpulse-deps/pipeline/requirements.txt
COPY gcp/requirements.txt /tmp/flightpulse-deps/gcp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/flightpulse-deps/requirements.txt -r /tmp/flightpulse-deps/gcp/requirements.txt pandas pyarrow
