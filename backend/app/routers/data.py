"""
/api/data
  POST /upload   — upload a CSV file, parse and store rows in memory
  GET  /rows     — list all stored rows (with optional filters)
  POST /rows     — add a single row manually
  DELETE /rows/{id} — remove a row
  GET  /export   — download all rows as CSV text
"""
import io
import csv
import uuid
from typing import Optional

from fastapi import APIRouter, HTTPException, UploadFile, File, Query
from fastapi.responses import StreamingResponse

from app.schemas import DataRow, DataUploadResponse

router = APIRouter()

# ── In-memory store (replace with a DB in production) ───────────────────────
_store: dict[str, DataRow] = {
    "seed-1": DataRow(id="seed-1", date="2026-05-01", product="Ноутбук Lenovo",     category="Електроніка", sales=245, price=25000),
    "seed-2": DataRow(id="seed-2", date="2026-05-02", product="Монітор Samsung",    category="Електроніка", sales=167, price=8500),
    "seed-3": DataRow(id="seed-3", date="2026-05-03", product="Клавіатура Logitech",category="Периферія",   sales=312, price=1200),
}


# ── Helpers ──────────────────────────────────────────────────────────────────

REQUIRED_HEADERS = {"Date", "Product", "Category", "Sales", "Price"}


def _parse_csv(text: str) -> list[DataRow]:
    reader = csv.DictReader(io.StringIO(text))
    if not REQUIRED_HEADERS.issubset(set(reader.fieldnames or [])):
        raise HTTPException(
            status_code=422,
            detail=f"CSV must contain headers: {', '.join(REQUIRED_HEADERS)}",
        )
    rows: list[DataRow] = []
    for i, row in enumerate(reader):
        try:
            rows.append(DataRow(
                id=f"csv-{uuid.uuid4().hex[:8]}",
                date=row["Date"].strip(),
                product=row["Product"].strip(),
                category=row["Category"].strip(),
                sales=int(row["Sales"]),
                price=float(row["Price"]),
            ))
        except (ValueError, KeyError) as exc:
            raise HTTPException(status_code=422, detail=f"Row {i + 2}: {exc}")
    return rows


# ── Routes ───────────────────────────────────────────────────────────────────

@router.post("/upload", response_model=DataUploadResponse)
async def upload_csv(file: UploadFile = File(...)):
    """
    Upload a CSV file. For each parsed row, if a row with the same
    (date, product, category) already exists in the store, it is
    replaced in place (keeping its original id). Otherwise the row
    is inserted as new. This makes re-uploading the same CSV — or an
    accidental double submission — safe and non-duplicating.
    """
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=415, detail="Only CSV files are accepted.")
    content = await file.read()
    rows = _parse_csv(content.decode("utf-8-sig"))

    existing_by_key = {
        (r.date, r.product, r.category): rid
        for rid, r in _store.items()
    }

    for row in rows:
        key = (row.date, row.product, row.category)
        existing_id = existing_by_key.get(key)
        if existing_id is not None:
            _store[existing_id] = row.model_copy(update={"id": existing_id})
        else:
            _store[row.id] = row
            existing_by_key[key] = row.id
    return DataUploadResponse(inserted=len(rows), rows=rows)


@router.get("/rows", response_model=list[DataRow])
def list_rows(
    product:  Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    date_from: Optional[str] = Query(None),
    date_to:   Optional[str] = Query(None),
):
    """Return all rows, optionally filtered."""
    rows = list(_store.values())
    if product:
        rows = [r for r in rows if product.lower() in r.product.lower()]
    if category:
        rows = [r for r in rows if category.lower() in r.category.lower()]
    if date_from:
        rows = [r for r in rows if r.date >= date_from]
    if date_to:
        rows = [r for r in rows if r.date <= date_to]
    return sorted(rows, key=lambda r: r.date)


@router.post("/rows", response_model=DataRow, status_code=201)
def add_row(row: DataRow):
    """Manually add a single data row."""
    if not row.id or row.id in _store:
        row = row.model_copy(update={"id": f"manual-{uuid.uuid4().hex[:8]}"})
    _store[row.id] = row
    return row


@router.delete("/rows/{row_id}", status_code=204)
def delete_row(row_id: str):
    """Delete a row by its id."""
    if row_id not in _store:
        raise HTTPException(status_code=404, detail="Row not found.")
    del _store[row_id]


@router.get("/export")
def export_csv():
    """Stream all rows as a CSV download."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Date", "Product", "Category", "Sales", "Price"])
    for row in sorted(_store.values(), key=lambda r: r.date):
        writer.writerow([row.date, row.product, row.category, row.sales, row.price])
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=data_export.csv"},
    )
