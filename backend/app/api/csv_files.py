"""Routes for uploading and listing CSV files (stored on S3)."""

import io
from uuid import UUID, uuid4

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.csv_file import CsvFile
from app.schemas.csv_file import CsvFileRead
from app.schemas.pagination import Page
from app.services import storage

router = APIRouter(prefix="/csv", tags=["csv"])


@router.get("", response_model=Page[CsvFileRead])
async def list_csv_files(
    db: AsyncSession = Depends(get_db),
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    total = await db.scalar(select(func.count()).select_from(CsvFile))
    result = await db.execute(
        select(CsvFile).order_by(CsvFile.uploaded_at.desc()).limit(limit).offset(offset)
    )
    return Page(
        items=list(result.scalars().all()),
        total=total or 0,
        limit=limit,
        offset=offset,
    )


@router.post("", response_model=list[CsvFileRead], status_code=201)
async def upload_csv_files(
    files: list[UploadFile] = File(...),
    db: AsyncSession = Depends(get_db),
):
    """Upload one or more CSVs: store each on S3 and persist its metadata.

    The whole batch is validated before anything is persisted, so a single
    invalid file rejects the request without leaving partial state behind.
    """
    if not files:
        raise HTTPException(status_code=400, detail="No files were uploaded.")

    # Validate and read every file up front so a single bad file rejects the
    # whole batch before anything is written to S3 or Postgres.
    bodies: list[tuple[str, bytes]] = []
    for file in files:
        if not file.filename or not file.filename.lower().endswith(".csv"):
            raise HTTPException(
                status_code=400, detail="Only .csv files are accepted."
            )
        body = await file.read()
        if not body.strip():
            raise HTTPException(
                status_code=400, detail=f"{file.filename} is empty."
            )
        bodies.append((file.filename, body))

    prepared: list[CsvFile] = []
    for filename, body in bodies:
        # Best-effort row/column count (does not fail the upload if unparsable).
        row_count: int | None = None
        column_count: int | None = None
        try:
            df = pd.read_csv(io.BytesIO(body))
            row_count, column_count = int(df.shape[0]), int(df.shape[1])
        except Exception:
            pass

        s3_key = f"{uuid4()}/{filename}"
        storage.upload_csv(s3_key, body)

        csv_file = CsvFile(
            filename=filename,
            s3_key=s3_key,
            size_bytes=len(body),
            row_count=row_count,
            column_count=column_count,
        )
        db.add(csv_file)
        prepared.append(csv_file)

    await db.commit()
    for csv_file in prepared:
        await db.refresh(csv_file)
    return prepared


@router.delete("/{csv_id}", status_code=204)
async def delete_csv_file(csv_id: UUID, db: AsyncSession = Depends(get_db)):
    csv_file = await db.get(CsvFile, csv_id)
    if csv_file is None:
        raise HTTPException(status_code=404, detail="CSV not found.")
    storage.delete_object(csv_file.s3_key)
    await db.delete(csv_file)
    await db.commit()
