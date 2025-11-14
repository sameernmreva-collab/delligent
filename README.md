# E-commerce Data Ingestion Exercise

This repository generates synthetic e-commerce data, ingests it into SQLite, and runs analytical queries.

## Setup
```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Workflow
```
python scripts/generate_data.py --rows 500
python scripts/ingest_sqlite.py --db data/ecommerce.sqlite3
python scripts/queries.py
pytest
```

## Git Workflow
```
git add .
git commit -m "Add ecommerce ingestion pipeline"
git push origin main
```

**Important:** DO NOT commit `data/ecommerce.sqlite3`.
