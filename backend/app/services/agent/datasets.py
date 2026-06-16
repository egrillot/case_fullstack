"""Dataset loading for the agent.

Datasets live as CSV objects on S3/MinIO (the user's uploads). This module turns
a list of (filename, s3_key) references into the in-memory DataFrames the agent
queries, plus the `dataset_info` string injected into its system prompt.

It deliberately knows nothing about the database: callers pass the CSV
references they fetched, keeping this (the data scientist's territory) free of
SQLAlchemy. Downloading goes through the shared storage service so there is a
single S3 client in the codebase.
"""

import io
import re

import pandas as pd

from app.services import storage


def table_name(filename: str) -> str:
    """Derive a valid SQL table name from a filename (mirrors the old CLI)."""
    stem = filename
    if stem.lower().endswith(".csv"):
        stem = stem[:-4]
    return re.sub(r"[^a-zA-Z0-9_]", "_", stem).strip("_").lower() or "dataset"


def load_datasets(refs: list[tuple[str, str]]) -> dict[str, pd.DataFrame]:
    """Download and parse every CSV reference into a {table_name: DataFrame} dict.

    Args:
        refs: list of (filename, s3_key) tuples. A file that fails to download
              or parse is skipped (logged), never crashing the whole run.

    Later refs win on a table-name clash, so names stay unique.
    """
    datasets: dict[str, pd.DataFrame] = {}
    for filename, s3_key in refs:
        try:
            body = storage.download_object(s3_key)
            df = pd.read_csv(io.BytesIO(body))
        except Exception as exc:  # noqa: BLE001 - best effort per file
            print(f"[datasets] skipping {filename!r} ({s3_key}): {exc}")
            continue
        datasets[table_name(filename)] = df
    return datasets


def describe(datasets: dict[str, pd.DataFrame]) -> str:
    """Build the `dataset_info` string fed to the agent's system prompt."""
    if not datasets:
        return "No datasets available."
    lines: list[str] = []
    for name, df in datasets.items():
        cols = ", ".join(df.columns.tolist())
        lines.append(
            f"- **{name}** ({df.shape[0]} rows, {df.shape[1]} columns)\n"
            f"  Columns: {cols}"
        )
    return "\n".join(lines)
