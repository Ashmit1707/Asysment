"""Collect numeric decisions while the existing checks run, including early returns."""
from contextlib import contextmanager
from contextvars import ContextVar

_active = ContextVar("interview_checks", default=None)


@contextmanager
def collect_checks():
    checks = []
    token = _active.set(checks)
    try:
        yield checks
    finally:
        _active.reset(token)


def disclose(name, raw_value, threshold, verdict, source):
    checks = _active.get()
    if checks is not None:
        checks.append(dict(name=name, raw_value=raw_value, threshold=threshold, verdict=verdict, source=source))


def within(name, value, limit, source, *, minimum=False):
    passed = value >= limit if minimum else value <= limit
    disclose(name, value, f"{'>=' if minimum else '<='} {limit}",
             "Gate passed" if passed else "Gate failed", source)
    return passed
