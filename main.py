from fastapi import FastAPI, HTTPException, Query
from typing import Optional, List, Dict
import os
import pyodbc
import snowflake.connector
import mysql.connector
from urllib.parse import urlparse 
from google.cloud import secretmanager
import pandas as pd
import json

app = FastAPI(title="MJ Data API", version="1.0.0")


@app.get("/")
def read_root() -> Dict[str, str]:
    return {"status": "ok"}


@app.get("/health")
def health() -> Dict[str, str]:
    return {"status": "healthy"}


def get_secret(secret_id: str, version_id: str = "latest") -> str:
    """Read a secret string from Google Secret Manager."""
    project_id = os.getenv("GCP_PROJECT_ID", "mj-bi-backend")

    client = secretmanager.SecretManagerServiceClient()
    name = f"projects/{project_id}/secrets/{secret_id}/versions/{version_id}"
    response = client.access_secret_version(name=name)
    return response.payload.data.decode("utf-8")


def extract_credentials(connection_string: str) -> Dict[str, Optional[str]]:
    url = urlparse(connection_string)
    return {
        "username": url.username,
        "password": url.password,
        "host": url.hostname,
        "database": url.path[1:] if url.path else None,
    }


class Database:
    """Available source parameters:
    - 'bc' (= business central)
    - 'nv' (= navision)
    - 'mg' (= magento)
    - 'sf' (= snowflake)
    """

    def __init__(self, source: str):
        self.source = source
        self.connection_string: Optional[str] = None
        self.cnxn = None
        self.cursor = None

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        print(f"Running Database.__exit__ (source={self.source})")
        self.disconnect()
        if exc_value:
            print("Error occured: Disconnected from database")
            print("\nExecution type:", exc_type)
            print("\nExecution value:", exc_value)
            print("\nTraceback:", traceback)

    def connect(self) -> None:
        if self.source == "bc":
            connection_string = get_secret("airflow-connections-business_central")
            credentials = extract_credentials(connection_string)
            server = credentials["host"]
            database = credentials["database"]
            username = credentials["username"]
            password = credentials["password"]

            # Use ODBC Driver 18 for SQL Server
            self.connection_string = (
                f"DRIVER={{ODBC Driver 18 for SQL Server}};SERVER={server};DATABASE={database};"
                f"UID={username};PWD={password}"
            )
            self.cnxn = pyodbc.connect(self.connection_string)
            self.cursor = self.cnxn.cursor()

        elif self.source == "nv":
            connection_string = get_secret("airflow-connections-navision")
            credentials = extract_credentials(connection_string)
            server = credentials["host"]
            database = credentials["database"]
            username = credentials["username"]
            password = credentials["password"]

            self.connection_string = (
                f"DRIVER={{SQL Server}};SERVER={server};DATABASE={database};UID={username};PWD={password}"
            )
            self.cnxn = pyodbc.connect(self.connection_string)
            self.cursor = self.cnxn.cursor()

        elif self.source == "mg":
            connection_string = get_secret("airflow-connections-magento")
            credentials = extract_credentials(connection_string)
            user = credentials["username"]
            password = credentials["password"]
            host = credentials["host"]
            database = credentials["database"]

            self.cnxn = mysql.connector.connect(
                user=user,
                password=password,
                host=host,
                database=database,
            )
            self.cursor = self.cnxn.cursor()

        elif self.source == "sf":
            credentials = json.loads(get_secret("snowflake-user-SVC_MONITOR"))
            self.cnxn = snowflake.connector.connect(**credentials)
            self.cursor = self.cnxn.cursor()

        else:
            raise ValueError("Unknown source")

        if self.cnxn is None or self.cursor is None:
            raise ValueError("Failed to connect to database")

    def disconnect(self) -> None:
        if self.cursor:
            self.cursor.close()
        if self.cnxn:
            self.cnxn.close()

    def execute_query(self, query: str) -> pd.DataFrame:
        if self.cnxn is None or self.cursor is None:
            raise ValueError("No connection to database")
        return pd.read_sql(query, self.cnxn)

    def get_column_index(self, columns: List[str], column_name: str) -> int:
        return columns.index(column_name)

    def get_order_numbers(self, results: List[List], columns: List[str], column_name: str) -> List:
        idx = self.get_column_index(columns, column_name)
        return [row[idx] for row in results]


@app.get("/stock", response_model=Dict[str, object])
def get_stock(
    limit: Optional[int] = Query(None, ge=1, le=100000),
    source: str = Query("bc", pattern="^(sf|mg|bc|nv)$"),
) -> Dict[str, object]:
    """Fetch rows from vw_MJ_stock_MW. Set a limit to reduce payload size."""
    sql = "SELECT * FROM vw_MJ_stock_MW"
    if limit:
        # Snowflake and SQL Server both support TOP or LIMIT, but syntax differs
        if source in {"sf", "mg"}:  # Snowflake or MySQL
            sql = f"{sql} LIMIT {int(limit)}"
        else:  # SQL Server
            sql = f"SELECT TOP {int(limit)} * FROM vw_MJ_stock_MW"

    try:
        with Database(source) as db:
            df = db.execute_query(sql)
    except Exception as exc:  # broad catch so the API returns a clean error
        raise HTTPException(status_code=500, detail=str(exc))

    # Convert DataFrame to JSON friendly payload
    records: List[Dict[str, object]] = df.to_dict(orient="records")
    return {
        "row_count": len(records),
        "data": records,
    }


# Optional utility endpoint to run an ad hoc SELECT query for debugging
# Secure behind auth or disable in production
@app.post("/query", response_model=Dict[str, object])
def run_query(payload: Dict[str, str]) -> Dict[str, object]:
    query = payload.get("query")
    source = payload.get("source", "sf")

    if not query:
        raise HTTPException(status_code=400, detail="Body must include a 'query' key")
    if not query.strip().lower().startswith("select"):
        raise HTTPException(status_code=400, detail="Only SELECT statements are allowed")

    try:
        with Database(source) as db:
            df = db.execute_query(query)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    return {
        "row_count": int(df.shape[0]),
        "data": df.to_dict(orient="records"),
    }


# Run with: uvicorn main:app --host 0.0.0.0 --port 8080
