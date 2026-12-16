FROM python:3.12-alpine
WORKDIR /app
COPY src/ /app/src/
COPY data/ /app/data/
COPY tests/ /app/tests/
