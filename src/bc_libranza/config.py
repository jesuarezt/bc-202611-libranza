"""Configuración del proyecto: rutas y variables de entorno (.env)."""

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

SQL_FILE = ROOT / "sql" / "kala_queries.sql"
PROCESSED_DIR = ROOT / "data" / "processed"
FIGURES_DIR = ROOT / "reports" / "figures"

BQ_TABLE = os.getenv("BQ_TABLE", "kalaplatform-reporting.external_share.test_head_of_data")


def billing_project() -> str:
    """Proyecto GCP donde corren los jobs (el guest solo lee la tabla)."""
    project = os.getenv("BQ_BILLING_PROJECT")
    if not project:
        raise RuntimeError("Define BQ_BILLING_PROJECT en .env (ver .env.example).")
    return project
