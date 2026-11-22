"""Ejecución de consultas nombradas en BigQuery con caché local en parquet."""

from functools import cache

import pandas as pd
import pydata_google_auth
from google.cloud import bigquery

from bc_libranza.config import PROCESSED_DIR, billing_project
from bc_libranza.sql_catalog import load_queries

_SCOPES = ["https://www.googleapis.com/auth/bigquery"]


@cache
def get_client() -> bigquery.Client:
    """Cliente autenticado vía navegador (OAuth de usuario), sin necesidad de gcloud."""
    credentials = pydata_google_auth.get_user_credentials(_SCOPES, use_local_webserver=True)
    return bigquery.Client(project=billing_project(), credentials=credentials)


def run_query(name: str, refresh: bool = False) -> pd.DataFrame:
    """Corre la consulta `name` del archivo .sql y cachea el resultado en data/processed."""
    cache_file = PROCESSED_DIR / f"{name}.parquet"
    if cache_file.exists() and not refresh:
        return pd.read_parquet(cache_file)
    sql = load_queries()[name]
    df = get_client().query(sql).to_dataframe()
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    df.to_parquet(cache_file, index=False)
    return df
