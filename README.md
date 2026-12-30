# Amazon India Sales Analytics

A local DuckDB and Streamlit application for exploring sales, products, regional patterns and planning scenarios. The pipeline cleans annual files, reconciles transaction totals and builds a reporting database. Delivered revenue excludes returns and cancellations. Forecasts are exploratory.

## Inputs

Obtain the authorized 2015–2025 dataset separately. Place amazon_india_products_catalog.csv and one transaction CSV ending in _YYYY.csv for each year in data/raw/. Keep the original column names and use an empty working data directory on the first run. The repository contains no sales records, database or notebook outputs.

## Build and run

Use Python 3.12. In a fresh virtual environment, run the following from the repository root.

    python -m pip install -r requirements.txt
    python pipeline.py
    python test_project.py
    python -m streamlit run app.py --server.address 127.0.0.1

The build writes local Parquet files, audit.csv and data/sales.db. Rebuilding replaces generated outputs. Close the dashboard before rebuilding. Run examples.sql against the generated database to inspect aggregate reconciliations.

State rankings work without map assets. For optional offline maps supply an authorized states.geojson FeatureCollection at the repository root with Polygon or MultiPolygon geometries and feature IDs matching the sales state names. Keep all source and generated data private.
