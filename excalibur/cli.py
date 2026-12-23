import os
from threading import Timer

import click

from . import __version__
from . import configuration as conf
from .operators.python_operator import PythonOperator
from .tasks import extract
from .tasks import split
from .utils.database import initialize_database
from .utils.database import reset_database
from .www.app import create_app


def abort_if_false(ctx, param, value):
    if not value:
        ctx.abort()


def _run(task_name, task_id):
    task_bag = {"split": split, "extract": extract}
    python_callable = task_bag[task_name]
    task = PythonOperator(python_callable, op_args=[task_id])
    task.execute()


@click.group()
@click.version_option(version=__version__)
def cli(*args, **kwargs):
    pass


@cli.command("initdb")
def initdb(*args, **kwargs):
    initialize_database()


@cli.command("resetdb")
def resetdb(*args, **kwargs):
    click.confirm("This will drop existing tables if they exist. Proceed?", abort=True)

    reset_database()
    initialize_database()


@cli.command("webserver")
def webserver(*args, **kwargs):
    # Idempotent: creates missing tables and upgrades older databases.
    initialize_database()

    port = int(
        os.environ.get("EXCALIBUR_WEB_PORT", conf.get("webserver", "web_server_port"))
    )
    host = os.environ.get(
        "EXCALIBUR_WEB_HOST", conf.get("webserver", "web_server_host")
    )

    # https://stackoverflow.com/a/54235461/2780127
    def open_browser():
        click.launch(f"http://127.0.0.1:{port}")

    if host in ("127.0.0.1", "localhost", "::1"):
        Timer(1, open_browser).start()

    app = create_app(conf)
    app.run(port=port, host=host, use_reloader=False)


@cli.command("worker")
def worker(*args, **kwargs):
    from celery.bin import worker

    from .executors.celery_executor import app as celery_app

    worker = worker.worker(app=celery_app)
    options = {
        "concurrency": int(conf.get("celery", "WORKER_CONCURRENCY")),
        "loglevel": conf.get("core", "LOGGING_LEVEL"),
    }
    worker.run(**options)


@cli.command("run")
@click.option("-t", "--task")
@click.option("-id", "--uuid")
def run(*args, **kwargs):
    _run(kwargs["task"], kwargs["uuid"])


@cli.command("extract")
@click.option(
    "-r",
    "--rule",
    "rule_path",
    required=True,
    type=click.Path(exists=True, dir_okay=False),
    help="Rule file, as downloaded from the Rules page.",
)
@click.option(
    "-f",
    "--format",
    "fmt",
    type=click.Choice(["csv", "excel", "json", "html", "markdown", "sqlite"]),
    default="csv",
    show_default=True,
    help="Output format.",
)
@click.option(
    "-o",
    "--output",
    type=click.Path(file_okay=False),
    default=".",
    show_default=True,
    help="Directory to write the tables to.",
)
@click.option(
    "-j",
    "--jobs",
    type=click.IntRange(min=1),
    default=1,
    show_default=True,
    help="Number of PDFs to process in parallel.",
)
@click.argument("paths", nargs=-1, required=True, type=click.Path(exists=True))
def extract_command(rule_path, fmt, output, jobs, paths):
    """Extract tables from many PDFs with a saved rule.

    PATHS are PDF files or directories of PDFs. Each page in the rule is
    read from every PDF with that rule's flavor, table areas and columns,
    and the tables of each PDF are written to OUTPUT as <name>.<format>
    (one file per table for csv, json, html and markdown).
    """
    from .batch import extract_all
    from .batch import find_pdfs
    from .batch import load_rule

    try:
        rule = load_rule(rule_path)
    except ValueError as exc:
        raise click.BadParameter(str(exc), param_hint="--rule") from exc
    pdfs = find_pdfs(paths)
    if not pdfs:
        raise click.UsageError("No PDF files found.")

    # All tables share one output directory, even for PDFs in different folders.
    sources = {}
    for pdf in pdfs:
        stem = os.path.normcase(os.path.splitext(os.path.basename(pdf))[0])
        if stem in sources:
            raise click.UsageError(
                f"{sources[stem]} and {pdf} would write to the same output. "
                "Rename one PDF or extract them to separate directories."
            )
        sources[stem] = pdf

    failed = 0
    for pdf, n_tables, error in extract_all(pdfs, rule, fmt, output, jobs=jobs):
        if error:
            failed += 1
            click.echo(f"{pdf}: failed: {error}", err=True)
        else:
            click.echo(f"{pdf}: {n_tables} table(s)")
    if failed:
        raise click.exceptions.Exit(1)
