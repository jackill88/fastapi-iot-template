from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from iot.api.dependencies import (
    get_tenant_file_upload_service,
    require_edge_admin,
)
from iot.domain.models.auth import HumanAuthContext
from iot.domain.models.file import StoredFile
from iot.services.tenant_files import (
    FileTooLargeError,
    TenantFileUploadService,
    TenantNotFoundError,
)

router = APIRouter()


@router.post(
    "/tenants/{tenant_id}/files",
    status_code=status.HTTP_201_CREATED,
    response_model=StoredFile,
    summary="Upload a file for a tenant",
    description=(
        "Stores an arbitrary file for the given tenant on local disk (prototype). "
        "Requires OAuth admin bearer token."
    ),
    responses={
        401: {"description": "Missing or invalid OAuth bearer token"},
        404: {"description": "Tenant not found"},
        413: {"description": "File exceeds maximum upload size"},
    },
)
async def upload_tenant_file(
    tenant_id: UUID,
    _auth: Annotated[HumanAuthContext, Depends(require_edge_admin)],
    service: Annotated[
        TenantFileUploadService | None,
        Depends(get_tenant_file_upload_service),
    ],
    file: Annotated[UploadFile, File(...)],
) -> StoredFile:
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="File storage not configured",
        )

    data = await file.read()
    filename = file.filename or "upload"

    try:
        return await service.upload(
            tenant_id,
            filename=filename,
            data=data,
            content_type=file.content_type,
        )
    except TenantNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tenant not found: {exc.tenant_id}",
        ) from exc
    except FileTooLargeError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=(
                f"File size {exc.size_bytes} bytes exceeds limit "
                f"{exc.max_bytes} bytes"
            ),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
