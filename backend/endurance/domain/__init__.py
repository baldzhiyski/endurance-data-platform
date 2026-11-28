"""Domain layer: training rules in plain Python.

Rule: nothing in this package imports FastAPI, HTTP or storage code. Data
sources and the API depend on the domain, never the other way round, so these
functions can be tested without a server and reused by every data source.
"""
