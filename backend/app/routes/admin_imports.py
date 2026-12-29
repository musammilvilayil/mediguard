"""Files with records, CSV or Excel. Mounted under /admin."""

from typing import Annotated

from fastapi import APIRouter, Depends, Form, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.dependencies import CurrentUser
from app.config import Settings, get_settings
from app.database.connection import get_db
from app.database.models import DataSource, DataSyncLog, User
from app.errors import ApiError
from app.schemas.records import DatasetOut, ImportList, ImportOut
from app.services.audit import Event, record
from app.services.importing import DATASETS, import_rows, read_table

router = APIRouter()
Db = Annotated[Session, Depends(get_db)]


def _columns(dataset: str) -> tuple[list[str], list[str]]:
    fields = DATASETS[dataset].model.model_fields.items()
    needed = [name for name, field in fields if field.is_required()]
    return needed, [name for name, field in fields if not field.is_required()]


@router.get("/imports/datasets", response_model=list[DatasetOut])
def datasets() -> list[dict]:
    """What can be imported, and the columns of each file."""
    return [
        {
            "dataset": name,
            "title": kind.title,
            "needed": _columns(name)[0],
            "optional": _columns(name)[1],
        }
        for name, kind in DATASETS.items()
    ]


@router.get("/imports/template/{dataset}", response_class=Response)
def template(dataset: str) -> Response:
    """An empty file with the right columns."""
    if dataset not in DATASETS:
        raise ApiError(404, "dataset_not_found", "There is no such kind of file.")
    needed, optional = _columns(dataset)
    return Response(
        ",".join([*needed, *optional]) + "\r\n",
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="mediguard-{dataset}.csv"'},
    )


@router.post("/imports", status_code=201, response_model=ImportOut)
def import_file(
    file: UploadFile,
    dataset: Annotated[str, Form()],
    source_id: Annotated[int, Form(description="For rows that name no source_code")],
    user: CurrentUser,
    db: Db,
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict:
    """Adds new records and updates known ones. Rows with a mistake are left out and named."""
    if dataset not in DATASETS:
        raise ApiError(422, "invalid_input", "Choose what kind of records the file holds.")
    source = db.get(DataSource, source_id)
    if source is None:
        raise ApiError(422, "invalid_input", "Choose where the records come from.")
    content = file.file.read(settings.max_upload_bytes + 1)
    if len(content) > settings.max_upload_bytes:
        raise ApiError(413, "file_too_large", "This file is too large. Split it into parts.")
    name = (file.filename or "file").replace("\\", "/").rsplit("/", 1)[-1][:255]
    try:
        rows = list(read_table(name, content))
    except ApiError:
        raise
    except Exception:  # a damaged file can break the readers in many ways
        raise ApiError(
            422, "unreadable_file", "This file cannot be read. Save it as .csv or .xlsx first."
        ) from None
    if not rows:
        raise ApiError(422, "empty_file", "There are no rows in this file.")
    result = import_rows(db, dataset, rows, source, user=user, file_name=name)
    record(
        db,
        user,
        Event.DATA_IMPORTED,
        dataset=dataset,
        added=result.added,
        updated=result.updated,
        rejected=result.rejected,
    )
    db.commit()
    return _imports(db, 1, 0)["items"][0]


@router.get("/imports", response_model=ImportList)
def imports(
    db: Db,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict:
    """Which file was loaded when, by whom and with what result."""
    return _imports(db, limit, offset)


def _imports(db: Session, limit: int, offset: int) -> dict:
    query = (
        select(DataSyncLog, DataSource.name, User.full_name)
        .outerjoin(DataSource, DataSource.source_id == DataSyncLog.source_id)
        .outerjoin(User, User.user_id == DataSyncLog.imported_by)
        .order_by(DataSyncLog.sync_id.desc())
    )
    same = "sync_id dataset file_name status rows_added rows_updated rows_rejected created_at"
    return {
        "total": db.scalar(select(func.count()).select_from(DataSyncLog)),
        "items": [
            {
                **{name: getattr(log, name) for name in same.split()},
                "source_name": source,
                "imported_by": person,
                "problems": log.problems or [],
            }
            for log, source, person in db.execute(query.limit(limit).offset(offset))
        ],
    }
