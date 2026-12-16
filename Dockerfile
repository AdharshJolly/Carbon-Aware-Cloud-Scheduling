FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 MPLBACKEND=Agg
WORKDIR /app

COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install --no-cache-dir .

COPY configs ./configs
COPY data/synthetic ./data/synthetic
COPY data/mappings ./data/mappings

ENTRYPOINT ["carbon-sim"]
CMD ["--config", "configs/default.yaml"]
