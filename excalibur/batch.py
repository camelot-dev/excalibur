"""Apply a saved rule to many PDFs without the web interface (#24)."""

import json
import os
from concurrent.futures import ProcessPoolExecutor

import camelot
from camelot.core import TableList

from .utils.rule import read_pdf_kwargs

FORMATS = {
    "csv": "csv",
    "excel": "xlsx",
    "json": "json",
    "html": "html",
    "markdown": "md",
    "sqlite": "db",
}


def load_rule(path):
    """Read a rule file downloaded from the Rules page."""
    with open(path, encoding="utf-8") as f:
        rule = json.load(f)
    if isinstance(rule, str):  # a rule stored as a JSON string inside JSON
        rule = json.loads(rule)
    if "flavor" not in rule or "pages" not in rule:
        raise ValueError(
            f"{path} is not an Excalibur rule: it needs 'flavor' and 'pages'"
        )
    return rule


def find_pdfs(paths):
    """The PDFs among ``paths``; a directory contributes the PDFs directly in it."""
    pdfs = []
    for path in paths:
        if os.path.isdir(path):
            pdfs.extend(
                os.path.join(path, name)
                for name in sorted(os.listdir(path))
                if name.lower().endswith(".pdf")
                and os.path.isfile(os.path.join(path, name))
            )
        else:
            pdfs.append(path)
    return pdfs


def extract_pdf(pdf, rule, fmt, output):
    """Extract the tables of one PDF with ``rule`` and export them.

    Returns ``(pdf, number_of_tables, error)``; ``error`` is None on success.
    """
    try:
        tables = []
        for page, kwargs in read_pdf_kwargs(rule):
            found = camelot.read_pdf(pdf, pages=str(page), **kwargs)
            tables.extend(found)
        tables = TableList(tables)
        stem = os.path.splitext(os.path.basename(pdf))[0]
        if len(tables):
            tables.export(os.path.join(output, f"{stem}.{FORMATS[fmt]}"), f=fmt)
        return pdf, len(tables), None
    except Exception as exc:  # noqa: BLE001 - one bad PDF must not stop the batch
        return pdf, 0, f"{type(exc).__name__}: {exc}"


def extract_all(pdfs, rule, fmt, output, jobs=1):
    """Yield ``extract_pdf`` results for every PDF, ``jobs`` at a time."""
    os.makedirs(output, exist_ok=True)
    if jobs <= 1:
        for pdf in pdfs:
            yield extract_pdf(pdf, rule, fmt, output)
        return
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        futures = [pool.submit(extract_pdf, pdf, rule, fmt, output) for pdf in pdfs]
        for future in futures:
            yield future.result()
