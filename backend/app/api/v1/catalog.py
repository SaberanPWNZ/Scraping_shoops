from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import ValidationError

from app.api.current_user import get_current_staff_user, get_current_user
from app.api.deps import get_catalog_service
from app.api.uploads import read_upload
from app.domain.models.user import User
from app.schemas.catalog import (
    CatalogFieldOut,
    CatalogSourceIn,
    CatalogSourceOut,
    CatalogSourceSave,
    ImportOutcomeOut,
    InspectIn,
    InspectOut,
    PreviewOut,
    catalog_fields,
)
from app.services.catalog_drafts import SourceDraft
from app.services.catalog_service import CatalogService

router = APIRouter()


def _draft(body: CatalogSourceIn) -> SourceDraft:
    return SourceDraft(**body.model_dump(include=set(SourceDraft.__dataclass_fields__)))


def _form_draft(raw: str) -> SourceDraft:
    try:
        return _draft(CatalogSourceIn.model_validate_json(raw))
    except ValidationError as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Некоректні налаштування джерела"
        ) from exc


@router.get("/fields", response_model=list[CatalogFieldOut])
async def list_fields(current_user: User = Depends(get_current_user)):
    return catalog_fields()


@router.get("/sources", response_model=list[CatalogSourceOut])
async def list_sources(
    current_user: User = Depends(get_current_user),
    service: CatalogService = Depends(get_catalog_service),
):
    return await service.list_sources()


@router.post("/inspect", response_model=InspectOut)
async def inspect_sheet(
    body: InspectIn,
    current_user: User = Depends(get_current_staff_user),
    service: CatalogService = Depends(get_catalog_service),
):
    return InspectOut.from_inspection(await service.inspect(body.url, body.gid, body.sheet_name))


@router.post("/inspect-file", response_model=InspectOut)
async def inspect_file(
    file: UploadFile = File(...),
    sheet_name: str = Form("", max_length=100),
    current_user: User = Depends(get_current_staff_user),
    service: CatalogService = Depends(get_catalog_service),
):
    content = await read_upload(file)
    return InspectOut.from_inspection(
        await service.inspect_file(content, file.filename or "", sheet_name)
    )


@router.post("/preview-file", response_model=PreviewOut)
async def preview_file(
    file: UploadFile = File(...),
    draft: str = Form(..., max_length=20000),
    source_id: int | None = None,
    current_user: User = Depends(get_current_staff_user),
    service: CatalogService = Depends(get_catalog_service),
):
    parsed = _form_draft(draft)
    content = await read_upload(file)
    table = await service.read_table(content, file.filename or "", parsed.sheet_name)
    return PreviewOut.from_preview(await service.preview(parsed, source_id, table))


@router.post("/preview", response_model=PreviewOut)
async def preview_source(
    body: CatalogSourceIn,
    source_id: int | None = None,
    current_user: User = Depends(get_current_staff_user),
    service: CatalogService = Depends(get_catalog_service),
):
    return PreviewOut.from_preview(await service.preview(_draft(body), source_id))


@router.post("/sources", response_model=CatalogSourceOut, status_code=status.HTTP_201_CREATED)
async def create_source(
    body: CatalogSourceSave,
    current_user: User = Depends(get_current_staff_user),
    service: CatalogService = Depends(get_catalog_service),
):
    return await service.create(body.name, _draft(body), body.is_active)


@router.put("/sources/{source_id}", response_model=CatalogSourceOut)
async def update_source(
    source_id: int,
    body: CatalogSourceSave,
    current_user: User = Depends(get_current_staff_user),
    service: CatalogService = Depends(get_catalog_service),
):
    return await service.update(source_id, body.name, _draft(body), body.is_active)


@router.delete("/sources/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_source(
    source_id: int,
    current_user: User = Depends(get_current_staff_user),
    service: CatalogService = Depends(get_catalog_service),
):
    await service.delete(source_id)


@router.post("/sources/{source_id}/import", response_model=ImportOutcomeOut)
async def import_source(
    source_id: int,
    current_user: User = Depends(get_current_staff_user),
    service: CatalogService = Depends(get_catalog_service),
):
    outcome = await service.import_source(await service.get(source_id))
    return ImportOutcomeOut(**outcome.as_dict())


@router.post("/sources/{source_id}/upload", response_model=ImportOutcomeOut)
async def upload_source_file(
    source_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_staff_user),
    service: CatalogService = Depends(get_catalog_service),
):
    content = await read_upload(file)
    outcome = await service.import_file(source_id, content, file.filename or "")
    return ImportOutcomeOut(**outcome.as_dict())
