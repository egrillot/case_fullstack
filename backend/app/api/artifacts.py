"""Route to download an agent-generated CSV (a `table` artifact).

Other artifacts are delivered inline in the messages response: sql/thinking via
`content`, figures via `figure_json`. Only generated tables stay on S3 and are
fetched here, on demand, when the user clicks "download" — they can be large, so
we don't ship them with every conversation load.
"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.message_artifact import MessageArtifact
from app.services import storage

router = APIRouter(prefix="/artifacts", tags=["artifacts"])


@router.get("/{artifact_id}/download")
async def download_artifact(artifact_id: UUID, db: AsyncSession = Depends(get_db)):
    """Stream the CSV bytes of a generated `table` artifact as an attachment."""
    artifact = await db.get(MessageArtifact, artifact_id)
    if artifact is None:
        raise HTTPException(status_code=404, detail="Artifact not found.")
    if artifact.kind != "table" or not artifact.s3_key:
        raise HTTPException(status_code=404, detail="No downloadable file for this artifact.")

    try:
        body = storage.download_object(artifact.s3_key)
    except Exception:
        raise HTTPException(status_code=502, detail="Could not fetch artifact content.")

    title = (artifact.meta or {}).get("title") or "table"
    filename = title if title.lower().endswith(".csv") else f"{title}.csv"
    return Response(
        content=body,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
