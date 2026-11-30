"""Storage layer: database tables and the code that reads and writes them.

Rule: the domain never imports from here. Storage converts between table rows
and domain objects, so the report functions work the same on the demo season,
on Strava data and on whatever is stored in PostgreSQL.
"""
