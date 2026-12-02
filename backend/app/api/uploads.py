from fastapi import HTTPException, UploadFile, status

from app.core.config import settings

_CHUNK = 1024 * 1024


async def read_upload(file: UploadFile) -> bytes:
    limit = settings.CATALOG_UPLOAD_MAX_MB * 1024 * 1024
    chunks, size = [], 0
    while chunk := await file.read(_CHUNK):
        size += len(chunk)
        if size > limit:
            raise HTTPException(
                status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                f"Файл більший за {settings.CATALOG_UPLOAD_MAX_MB} МБ",
            )
        chunks.append(chunk)
    if not size:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Файл порожній")
    return b"".join(chunks)
