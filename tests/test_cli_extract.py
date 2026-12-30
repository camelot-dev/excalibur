import json
import os
from io import BytesIO

import pytest
from click.testing import CliRunner
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.platypus import PageBreak
from reportlab.platypus import SimpleDocTemplate
from reportlab.platypus import Table
from reportlab.platypus import TableStyle

from excalibur.cli import cli
from excalibur.utils.rule import read_pdf_kwargs

LATTICE_RULE = {
    "flavor": "Lattice",
    "process_background": False,
    "line_scale": 15,
    "split_text": False,
    "flag_size": False,
    "pages": {"1": {"table_areas": None, "columns": None}},
}


def _table_pdf(path, pages=1):
    buffer = BytesIO()
    document = SimpleDocTemplate(buffer, pagesize=letter)
    story = []
    for page in range(pages):
        table = Table(
            [["Item", "Qty"], ["Apples", str(page + 2)], ["Pears", "5"]],
            colWidths=[200, 80],
        )
        table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 1, colors.black)]))
        story += [table, PageBreak()]
    document.build(story[:-1])
    path.write_bytes(buffer.getvalue())
    return path


def _rule(tmp_path, rule=LATTICE_RULE):
    path = tmp_path / "rule.json"
    path.write_text(json.dumps(rule))
    return str(path)


def test_extract_directory_of_pdfs_to_csv(tmp_path):
    pdfs = tmp_path / "pdfs"
    pdfs.mkdir()
    _table_pdf(pdfs / "a.pdf")
    _table_pdf(pdfs / "b.pdf")
    (pdfs / "notes.txt").write_text("not a pdf")
    out = tmp_path / "out"

    result = CliRunner().invoke(
        cli, ["extract", "--rule", _rule(tmp_path), "-o", str(out), str(pdfs)]
    )

    assert result.exit_code == 0, result.output
    assert sorted(os.listdir(out)) == [
        "a-page-1-table-1.csv",
        "b-page-1-table-1.csv",
    ]
    assert "Apples" in (out / "a-page-1-table-1.csv").read_text()
    assert "1 table(s)" in result.output


def test_extract_reads_every_page_in_the_rule(tmp_path):
    rule = dict(LATTICE_RULE, pages={"1": {}, "2": {}})
    pdf = _table_pdf(tmp_path / "two.pdf", pages=2)
    out = tmp_path / "out"

    result = CliRunner().invoke(
        cli,
        [
            "extract",
            "-r",
            _rule(tmp_path, rule),
            "-f",
            "excel",
            "-o",
            str(out),
            str(pdf),
        ],
    )

    assert result.exit_code == 0, result.output
    assert os.listdir(out) == ["two.xlsx"]
    assert "2 table(s)" in result.output


def test_extract_in_parallel(tmp_path):
    pdfs = [str(_table_pdf(tmp_path / f"{n}.pdf")) for n in "abc"]
    out = tmp_path / "out"

    result = CliRunner().invoke(
        cli, ["extract", "-r", _rule(tmp_path), "-j", "2", "-o", str(out), *pdfs]
    )

    assert result.exit_code == 0, result.output
    assert len(os.listdir(out)) == 3


def test_a_failing_pdf_is_reported_and_the_rest_still_run(tmp_path):
    good = _table_pdf(tmp_path / "good.pdf")
    bad = tmp_path / "bad.pdf"
    bad.write_bytes(b"this is not a pdf")
    out = tmp_path / "out"

    result = CliRunner().invoke(
        cli, ["extract", "-r", _rule(tmp_path), "-o", str(out), str(bad), str(good)]
    )

    assert result.exit_code == 1
    assert "bad.pdf: failed" in result.output
    assert os.listdir(out) == ["good-page-1-table-1.csv"]


def test_extract_rejects_a_file_that_is_not_a_rule(tmp_path):
    pdf = _table_pdf(tmp_path / "a.pdf")
    rule = tmp_path / "rule.json"
    rule.write_text(json.dumps({"pages": {}}))

    result = CliRunner().invoke(cli, ["extract", "-r", str(rule), str(pdf)])

    assert result.exit_code == 2
    assert "not an Excalibur rule" in result.output


@pytest.mark.parametrize("flavor", ["Stream", "stream"])
def test_rule_kwargs_rename_legacy_stream_options(flavor):
    rule = {
        "flavor": flavor,
        "row_close_tol": 2,
        "col_close_tol": 0,
        "pages": {"3": {"table_areas": ["10,700,500,100"], "columns": None}},
    }
    assert list(read_pdf_kwargs(rule)) == [
        (
            "3",
            {
                "flavor": "stream",
                "row_tol": 2,
                "column_tol": 0,
                "table_areas": ["10,700,500,100"],
            },
        )
    ]


@pytest.mark.parametrize(
    ("columns", "expected"),
    [
        (["125,200,405,480"], ["125,200", "405,480", "125,200,405,480"]),
        (["125,200"], ["125,200", "", "125,200"]),
        (["125", "405", "480"], ["125", "405", "480"]),
        ([], None),
        (None, None),
    ],
)
def test_stream_columns_for_copied_table_areas(columns, expected):
    # A full-width bottom area was drawn before two side-by-side top areas.
    selection = {
        "table_areas": ["20,670,575,610", "20,730,290,675", "300,730,575,675"],
        "columns": columns.copy() if columns is not None else None,
    }
    rule = {"flavor": "Stream", "pages": {"1": selection, "2": selection}}
    actual = [opts.get("columns") for _, opts in read_pdf_kwargs(rule)]
    assert actual == [expected, expected]
    assert selection["columns"] == columns


def test_rule_kwargs_drop_columns_for_lattice():
    rule = dict(LATTICE_RULE, pages={"1": {"columns": ["100,200"]}})
    [(_, kwargs)] = read_pdf_kwargs(rule)
    assert "columns" not in kwargs
