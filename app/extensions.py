"""Extensions, created once and unbound. Bound to the app in the factory.

They live here rather than in app/__init__.py so that models/ can import db
without importing the factory, which would be a circular import.
"""

from __future__ import annotations

from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
migrate = Migrate()
