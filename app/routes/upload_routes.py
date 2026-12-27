from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from sqlalchemy.orm import Session
from app.security import get_current_user
from app.database import get_db
from app.state import app_state
from app.utils.file_parser import (
    parse_csv_excel_to_df,
    extract_text_from_pdf,
    chunk_text,
)
from app.alerts.alert_engine import check_new_stocks, check_price_drop

router = APIRouter()

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB


@router.post("/upload")
async def upload_file(
    file: UploadFile = File(...),
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    filename = (file.filename or "").lower()
    content = await file.read()

    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File too large (max 10 MB)")

    if filename.endswith(".pdf") or file.content_type == "application/pdf":
        text = extract_text_from_pdf(content)
        chunks = chunk_text(text)
        app_state["pdf_chunks"] = chunks
        return {
            "message": f"PDF processed ({len(chunks)} chunks indexed for AI chat)",
            "chunks": len(chunks),
            "type": "pdf",
        }

    if filename.endswith((".csv", ".xlsx", ".xls")):
        try:
            raw_df, numeric_df, cols = parse_csv_excel_to_df(content, file.filename or "")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Could not parse file: {exc}")

        if raw_df.empty:
            raise HTTPException(status_code=400, detail="File contains no rows")

        app_state["raw_df"] = raw_df
        app_state["numeric_df"] = numeric_df
        app_state["columns"] = cols
        app_state["source"] = "user"

        try:
            check_new_stocks(db)
            check_price_drop(db)
        except Exception as exc:
            print(f"Post-upload alert check warning: {exc}")

        return {
            "message": f"Uploaded {file.filename} ({len(raw_df)} stocks loaded)",
            "rows": len(raw_df),
            "columns": cols,
            "type": "dataset",
        }

    raise HTTPException(
        status_code=400,
        detail="Unsupported file type. Upload .csv, .xlsx, or .pdf",
    )
