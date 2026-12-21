"""Data source adapters. Each returns model records and never invents values:
on failure it raises SourceError and the caller keeps the last good snapshot."""


class SourceError(Exception):
    pass
