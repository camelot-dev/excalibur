import json
import os
import shutil
import zipfile
from io import BytesIO

import pytest
from pypdf import PdfWriter
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate
from reportlab.platypus import Spacer
from reportlab.platypus import Table
from reportlab.platypus import TableStyle

from excalibur import configuration as conf
from excalibur.executors import get_default_executor
from excalibur.utils.database import initialize_database
from excalibur.www.app import create_app


@pytest.fixture
def client(monkeypatch):
    initialize_database()
    executor = get_default_executor()

    def execute_async(command):
        from excalibur.cli import _run

        _run(command[-3], command[-1])

    monkeypatch.setattr(executor, "execute_async", execute_async)
    application = create_app(conf)
    application.config["TESTING"] = True
    return application.test_client()


def _table_pdf(item="Apples"):
    buffer = BytesIO()
    document = SimpleDocTemplate(buffer, pagesize=letter)
    rows = [
        ["Item", "Qty", "Price"],
        [item, "2", "1.50"],
        ["Pears", "5", "2.00"],
        ["Total", "", "11.50"],
    ]
    table = Table(rows, colWidths=[200, 80, 80])
    table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 1, colors.black)]))
    document.build([table])
    return buffer.getvalue()


def _blank_pdf():
    buffer = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    writer.write(buffer)
    return buffer.getvalue()


def _upload(client, pdf_bytes, filename, pages="1"):
    response = client.post(
        "/files",
        data={"file-0": (BytesIO(pdf_bytes), filename), "pages": pages},
        content_type="multipart/form-data",
    )
    assert response.status_code == 200
    return response.get_json()["file_id"]


def _start_job(client, file_id, rule):
    response = client.post(
        "/jobs",
        data={
            "file_id": file_id,
            "rule_id": "",
            "rule_options": json.dumps(rule),
        },
    )
    assert response.status_code == 200
    return response.get_json()["job_id"]


def _remove_upload(file_id):
    shutil.rmtree(os.path.join(conf.PDFS_FOLDER, file_id), ignore_errors=True)


def test_lattice_extracts_ruled_table(client):
    file_id = _upload(client, _table_pdf(), "table.pdf")
    try:
        workspace = client.get(f"/workspaces/{file_id}")
        assert workspace.status_code == 200
        assert b"Workspace - table.pdf" in workspace.data
        assert b"Internal Server Error" not in workspace.data

        job_id = _start_job(
            client,
            file_id,
            {
                "flavor": "Lattice",
                "process_background": False,
                "line_scale": 15,
                "split_text": False,
                "flag_size": False,
                "pages": {"1": {"table_areas": None, "columns": None}},
            },
        )
        job = client.get(f"/jobs/{job_id}")
        assert job.status_code == 200
        assert b"Apples" in job.data
        assert b"Pears" in job.data
        assert b"11.50" in job.data
    finally:
        _remove_upload(file_id)


def test_workspace_can_extract_a_subset_of_previewed_pages(client):
    writer = PdfWriter()
    for item in ("Apples", "Oranges"):
        writer.append(BytesIO(_table_pdf(item)))
    pdf = BytesIO()
    writer.write(pdf)
    file_id = _upload(client, pdf.getvalue(), "two.pdf", pages="all")
    try:
        workspace = client.get(f"/workspaces/{file_id}")
        for page in (1, 2):
            assert f'id="include-page-{page}" checked'.encode() in workspace.data
        assert b'id="only-with-areas"' in workspace.data

        # An included page with no drawn area still gets whole-page detection.
        job_id = _start_job(
            client,
            file_id,
            {"flavor": "Lattice", "pages": {"2": {"table_areas": None}}},
        )
        job = client.get(f"/jobs/{job_id}")
        assert b"Oranges" in job.data
        assert b"Apples" not in job.data
    finally:
        _remove_upload(file_id)


def test_stream_accepts_legacy_tolerance_names(client):
    file_id = _upload(client, _table_pdf(), "table.pdf")
    try:
        job_id = _start_job(
            client,
            file_id,
            {
                "flavor": "Stream",
                "row_close_tol": 2,
                "col_close_tol": 0,
                "split_text": False,
                "flag_size": False,
                "pages": {"1": {"table_areas": None, "columns": None}},
            },
        )
        job = client.get(f"/jobs/{job_id}")
        assert job.status_code == 200
        assert b"Apples" in job.data
        assert b"Please wait while the tables are extracted." not in job.data
    finally:
        _remove_upload(file_id)


def test_lattice_on_blank_pdf_finishes_with_no_tables(client):
    file_id = _upload(client, _blank_pdf(), "blank.pdf")
    try:
        job_id = _start_job(
            client,
            file_id,
            {
                "flavor": "Lattice",
                "process_background": False,
                "line_scale": 15,
                "split_text": False,
                "flag_size": False,
                "pages": {"1": {"table_areas": None, "columns": None}},
            },
        )
        job = client.get(f"/jobs/{job_id}")
        body = job.data
        assert job.status_code == 200
        assert b"No tables were found" in body
        assert b"Please wait while the tables are extracted." not in body
    finally:
        _remove_upload(file_id)


_LATTICE_RULE = {
    "flavor": "Lattice",
    "process_background": False,
    "line_scale": 15,
    "split_text": False,
    "flag_size": False,
    "pages": {"1": {"table_areas": None, "columns": None}},
}


@pytest.mark.parametrize(
    "fmt,magic,ext",
    [
        ("CSV", b"Item", ".csv"),
        ("JSON", b"[", ".json"),
        ("HTML", b"<table", ".html"),
        ("Excel", b"PK", ".xlsx"),
    ],
)
def test_download_every_format(client, fmt, magic, ext):
    # Excel used to 500: it is written as a plain .xlsx, not a .zip (#196).
    # With a single table the file itself is sent, not a zip holding it (#135).
    file_id = _upload(client, _table_pdf(), "table.pdf")
    try:
        job_id = _start_job(client, file_id, _LATTICE_RULE)
        response = client.post("/download", data={"job_id": job_id, "format": fmt})
        assert response.status_code == 200
        assert response.data.lstrip(b'"').startswith(magic)
        disposition = response.headers["Content-Disposition"]
        assert disposition.startswith("attachment")
        assert disposition.rstrip('"').endswith(ext)
    finally:
        _remove_upload(file_id)


def _two_tables_pdf():
    buffer = BytesIO()
    document = SimpleDocTemplate(buffer, pagesize=letter)
    style = TableStyle([("GRID", (0, 0), (-1, -1), 1, colors.black)])
    first = Table([["A", "B"], ["1", "2"]], colWidths=[120, 120])
    second = Table([["C", "D"], ["3", "4"]], colWidths=[120, 120])
    first.setStyle(style)
    second.setStyle(style)
    document.build([first, Spacer(1, 200), second])
    return buffer.getvalue()


@pytest.mark.parametrize("fmt", ["CSV", "JSON", "HTML"])
def test_download_several_tables_is_a_zip(client, fmt):
    file_id = _upload(client, _two_tables_pdf(), "two.pdf")
    try:
        job_id = _start_job(client, file_id, _LATTICE_RULE)
        response = client.post("/download", data={"job_id": job_id, "format": fmt})
        assert response.status_code == 200
        with zipfile.ZipFile(BytesIO(response.data)) as archive:
            assert len(archive.namelist()) == 2
    finally:
        _remove_upload(file_id)


def test_excel_download_without_tables_is_404(client):
    file_id = _upload(client, _blank_pdf(), "blank.pdf")
    try:
        job_id = _start_job(client, file_id, _LATTICE_RULE)
        response = client.post("/download", data={"job_id": job_id, "format": "Excel"})
        assert response.status_code == 404
    finally:
        _remove_upload(file_id)


def test_split_error_is_shown_instead_of_processing(client):
    file_id = _upload(client, b"this is not a pdf", "broken.pdf")
    try:
        workspace = client.get(f"/workspaces/{file_id}")
        assert workspace.status_code == 200
        assert b"Could not process this PDF" in workspace.data
        assert b"Upload another PDF" in workspace.data
        assert b"data-processing" not in workspace.data
    finally:
        _remove_upload(file_id)


def test_extract_error_is_shown_instead_of_processing(client):
    file_id = _upload(client, _table_pdf(), "table.pdf")
    try:
        job_id = _start_job(
            client,
            file_id,
            {
                "flavor": "Lattice",
                "line_scale": "not a number",
                "pages": {"1": {"table_areas": None, "columns": None}},
            },
        )
        job = client.get(f"/jobs/{job_id}")
        assert job.status_code == 200
        assert b"Table extraction failed" in job.data
        assert f"/workspaces/{file_id}".encode() in job.data
        assert b"data-processing" not in job.data
    finally:
        _remove_upload(file_id)


@pytest.mark.parametrize(
    "fmt", ["../../leaked", "../../leaked/", "csv/../../../leaked", "nope"]
)
def test_download_rejects_unknown_format(client, fmt):
    # `format` used to be joined into the path unchecked, so a crafted value
    # served any *.zip / *.xlsx from outside the job directory.
    leaked = os.path.join(os.path.dirname(conf.PDFS_FOLDER), "leaked")
    os.makedirs(leaked, exist_ok=True)
    with open(os.path.join(leaked, "secret.zip"), "wb") as fh:
        fh.write(b"PK-secret")
    file_id = _upload(client, _table_pdf(), "table.pdf")
    try:
        job_id = _start_job(client, file_id, _LATTICE_RULE)
        response = client.post("/download", data={"job_id": job_id, "format": fmt})
        assert response.status_code == 400
        assert b"PK-secret" not in response.data
    finally:
        _remove_upload(file_id)
        shutil.rmtree(leaked, ignore_errors=True)


def test_download_unknown_job_is_404(client):
    response = client.post("/download", data={"job_id": "nope", "format": "csv"})
    assert response.status_code == 404
