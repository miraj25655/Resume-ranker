"""
Resume and AnalysisSession models.
- AnalysisSession: groups resumes under one JD analysis job.
- Resume: individual resume file with extracted data and score.
"""

import json
from datetime import datetime, timezone
from ..extensions import db


class AnalysisSession(db.Model):
    """
    Represents a single analysis run: one job description
    against multiple uploaded resumes.
    """
    __tablename__ = "analysis_sessions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    job_title = db.Column(db.String(200), nullable=True)
    job_description = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), default="pending")  # pending | processing | done | failed
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    # Child resumes
    resumes = db.relationship("Resume", backref="session", lazy=True, cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "job_title": self.job_title,
            "job_description": self.job_description,
            "status": self.status,
            "created_at": self.created_at.isoformat(),
            "resume_count": len(self.resumes),
        }


class Resume(db.Model):
    """
    Represents an uploaded resume file with extracted info and AI score.
    """
    __tablename__ = "resumes"

    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey("analysis_sessions.id"), nullable=False)
    filename = db.Column(db.String(300), nullable=False)
    file_path = db.Column(db.String(500), nullable=True)
    candidate_name = db.Column(db.String(200), nullable=True)
    candidate_email = db.Column(db.String(200), nullable=True)

    # Raw extracted text from PDF/DOCX
    raw_text = db.Column(db.Text, nullable=True)

    # JSON-encoded lists of extracted entities
    skills_json = db.Column(db.Text, default="[]")         # list of skills
    experience_json = db.Column(db.Text, default="[]")     # list of experience entries
    education_json = db.Column(db.Text, default="[]")      # list of education entries
    keywords_json = db.Column(db.Text, default="[]")       # extracted keywords

    # Scoring fields
    overall_score = db.Column(db.Float, default=0.0)       # 0–100
    skills_score = db.Column(db.Float, default=0.0)
    experience_score = db.Column(db.Float, default=0.0)
    education_score = db.Column(db.Float, default=0.0)
    semantic_score = db.Column(db.Float, default=0.0)

    # Missing skills (compared to JD)
    missing_skills_json = db.Column(db.Text, default="[]")

    # AI improvement suggestions
    suggestions_json = db.Column(db.Text, default="[]")

    rank = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    # ── JSON helpers ──────────────────────────────────────────────────────────

    @property
    def skills(self):
        return json.loads(self.skills_json or "[]")

    @skills.setter
    def skills(self, value):
        self.skills_json = json.dumps(value)

    @property
    def experience(self):
        return json.loads(self.experience_json or "[]")

    @experience.setter
    def experience(self, value):
        self.experience_json = json.dumps(value)

    @property
    def education(self):
        return json.loads(self.education_json or "[]")

    @education.setter
    def education(self, value):
        self.education_json = json.dumps(value)

    @property
    def keywords(self):
        return json.loads(self.keywords_json or "[]")

    @keywords.setter
    def keywords(self, value):
        self.keywords_json = json.dumps(value)

    @property
    def missing_skills(self):
        return json.loads(self.missing_skills_json or "[]")

    @missing_skills.setter
    def missing_skills(self, value):
        self.missing_skills_json = json.dumps(value)

    @property
    def suggestions(self):
        return json.loads(self.suggestions_json or "[]")

    @suggestions.setter
    def suggestions(self, value):
        self.suggestions_json = json.dumps(value)

    def to_dict(self):
        return {
            "id": self.id,
            "session_id": self.session_id,
            "filename": self.filename,
            "candidate_name": self.candidate_name,
            "candidate_email": self.candidate_email,
            "skills": self.skills,
            "experience": self.experience,
            "education": self.education,
            "keywords": self.keywords,
            "overall_score": round(self.overall_score, 2),
            "skills_score": round(self.skills_score, 2),
            "experience_score": round(self.experience_score, 2),
            "education_score": round(self.education_score, 2),
            "semantic_score": round(self.semantic_score, 2),
            "missing_skills": self.missing_skills,
            "suggestions": self.suggestions,
            "rank": self.rank,
            "created_at": self.created_at.isoformat(),
        }
