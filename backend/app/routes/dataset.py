
from fastapi import APIRouter, UploadFile, File, HTTPException
import pandas as pd
from pathlib import Path
from io import BytesIO
from uuid import uuid4

router = APIRouter(
    prefix="/api/dataset",
    tags=["Dataset"]
)

# Store uploaded datasets inside backend/uploads
UPLOAD_DIR = Path(__file__).resolve().parents[2] / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@router.post("/upload")
async def upload_dataset(file: UploadFile = File(...)):

    # 1. Check file extension
    if not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=400,
            detail="Only CSV files are allowed"
        )

    # 2. Read uploaded file
    contents = await file.read()

    if len(contents) == 0:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty"
        )

    if len(contents) > 10 * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail="File size must not exceed 10 MB"
        )

    # 3. Convert CSV into a Pandas DataFrame
    try:
        df = pd.read_csv(BytesIO(contents))
    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Unable to read CSV file"
        )

    if df.empty or len(df.columns) == 0:
        raise HTTPException(
            status_code=400,
            detail="CSV contains no usable data"
        )

    # 4. Generate a unique dataset ID
    dataset_id = str(uuid4())

    # 5. Save uploaded dataset
    file_path = UPLOAD_DIR / f"{dataset_id}.csv"
    file_path.write_bytes(contents)

    # 6. Return dataset information
    return {
        "success": True,
        "message": "Dataset uploaded successfully",
        "dataset_id": dataset_id,
        "filename": file.filename,
        "total_rows": len(df),
        "total_columns": len(df.columns),
        "columns": df.columns.tolist(),
        "preview": df.head(5).fillna("").to_dict(orient="records")
    }
