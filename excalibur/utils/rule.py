"""Turn a saved rule into keyword arguments for ``camelot.read_pdf``."""

from camelot.utils import bbox_from_str

# Camelot 2 renamed the stream tolerances. The web UI still posts the old names.
LEGACY_KWARGS = {
    "row_close_tol": "row_tol",
    "col_close_tol": "column_tol",
}


def _columns_for_areas(areas, separators):
    # Camelot reads tables from top to bottom, regardless of drawing order.
    boxes = sorted(map(bbox_from_str, areas), key=lambda box: box[1], reverse=True)
    positions = [x for x in separators.split(",") if x.strip()]
    # An empty string lets Stream detect columns in an area with no separators.
    return [
        ",".join(x for x in positions if left < float(x) < right)
        for left, _, right, _ in boxes
    ]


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
        elif flavor == "stream":
            # Workspace separators span the page, but Camelot expects
            # a separate column string for each table area.
            areas = kwargs.get("table_areas") or []
            columns = kwargs.get("columns") or []
            if not columns:
                kwargs.pop("columns", None)
            elif len(areas) > 1 and len(columns) == 1:
                kwargs["columns"] = _columns_for_areas(areas, columns[0])
        yield (
            page,
            {
                LEGACY_KWARGS.get(key, key): value
                for key, value in kwargs.items()
                if value is not None
            },
        )
