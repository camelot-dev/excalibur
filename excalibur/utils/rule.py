"""Turn a saved rule into keyword arguments for ``camelot.read_pdf``."""

# Camelot 2 renamed the stream tolerances. The web UI still posts the old names.
LEGACY_KWARGS = {
    "row_close_tol": "row_tol",
    "col_close_tol": "column_tol",
}


def read_pdf_kwargs(rule_options):
    """Yield ``(page, kwargs)`` for each page of a rule.

    ``rule_options`` is a rule as saved by the web interface and downloaded
    from the Rules page: a flavor, its settings, and ``pages`` mapping page
    numbers (as strings) to their ``table_areas`` and ``columns``.
    """
    options = dict(rule_options)
    flavor = options.pop("flavor").lower()
    pages = options.pop("pages")
    for page, page_options in pages.items():
        kwargs = dict(page_options or {})
        kwargs.update(options)
        kwargs["flavor"] = flavor
        if flavor == "lattice":
            kwargs.pop("columns", None)
        yield (
            page,
            {
                LEGACY_KWARGS.get(key, key): value
                for key, value in kwargs.items()
                if value is not None
            },
        )
