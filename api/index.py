"""Vercel entry point.

Vercel's Python runtime looks for a module-level `app` in `api/index.py`.
"""

from coc.http_app import app  # noqa: F401
