"""
User model — stores registered users with hashed passwords.
"""

from datetime import datetime, timezone
from ..extensions import db


class User(db.Model):
    """Represents a registered user in the system."""
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(200), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), default="user")  # 'user' or 'admin'
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    # Relationship: a user has many analysis sessions
    sessions = db.relationship("AnalysisSession", backref="user", lazy=True, cascade="all, delete-orphan")

    def to_dict(self):
        """Serialize user to JSON-safe dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "role": self.role,
            "created_at": self.created_at.isoformat(),
        }
