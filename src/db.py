"""Small DuckDB helper. All layers use it."""


def scalar(con, sql, params=None):
    """Run a query that gives back one value, and read the full result.

    DuckDB 2.0 gives an error if one result is half-read and I run something else
    on the same connection. So here I always use fetchall(), not fetchone().
    """
    return con.execute(sql, params or []).fetchall()[0][0]
