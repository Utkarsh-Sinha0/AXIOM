"""
Backward-compatible exceptions module.

Historically, exceptions lived in `app.exceptions`. The canonical implementation
is now in `app.core.exceptions`. Keep this module as a thin re-export layer to
avoid duplicate definitions drifting over time.
"""

from app.core.exceptions import *  # noqa: F403

