"""Routes for uploading and listing CSV files (stored on S3)."""

import io
from uuid import UUID, uuid4

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.csv_file import CsvFile
from app.schemas.csv_file import CsvFileRead
from app.services import storage

router = APIRouter(prefix="/csv", tags=["csv"])


@router.get("", response_model=list[CsvFileRead])
async def list_csv_files(db: AsyncSession = Depends(get_db)):
    """List all uploaded CSVs with their metadata (name, size, date...)."""
    result = await db.execute(select(CsvFile).order_by(CsvFile.uploaded_at.desc()))
    return result.scalars().all()


@router.post("", response_model=CsvFileRead, status_code=201)
async def upload_csv_file(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    """Upload a CSV: store it on S3 and persist its metadata in Postgres."""
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are accepted.")

    body = await file.read()

    # Best-effort row/column count (does not fail the upload if unparsable).
    row_count: int | None = None
    column_count: int | None = None
    try:
        df = pd.read_csv(io.BytesIO(body))
        row_count, column_count = int(df.shape[0]), int(df.shape[1])
    except Exception:
        pass

    s3_key = f"{uuid4()}/{file.filename}"
    storage.upload_csv(s3_key, body)

    csv_file = CsvFile(
        filename=file.filename,
        s3_key=s3_key,
        size_bytes=len(body),
        row_count=row_count,
        column_count=column_count,
    )
    db.add(csv_file)
    await db.commit()
    await db.refresh(csv_file)
    return csv_file


@router.delete("/{csv_id}", status_code=204)
async def delete_csv_file(csv_id: UUID, db: AsyncSession = Depends(get_db)):
    csv_file = await db.get(CsvFile, csv_id)
    if csv_file is None:
        raise HTTPException(status_code=404, detail="CSV not found.")
    storage.delete_object(csv_file.s3_key)
    await db.delete(csv_file)
    await db.commit()
