from datetime import datetime
from app.extensions import db

class Score(db.Model):
    __tablename__ = 'scores'

    id = db.Column(db.Integer, primary_key=True)
    candidate_id = db.Column(db.Integer, db.ForeignKey('candidates.id'), nullable=False)
    job_id = db.Column(db.Integer, db.ForeignKey('jobs.id'), nullable=False)
    total_score = db.Column(db.Float, default=0.0)
    skills_score = db.Column(db.Float, default=0.0)
    experience_score = db.Column(db.Float, default=0.0)
    education_score = db.Column(db.Float, default=0.0)
    keyword_score = db.Column(db.Float, default=0.0)
    matched_skills = db.Column(db.JSON, default=list)
    missing_skills = db.Column(db.JSON, default=list)
    strengths = db.Column(db.JSON, default=list)
    ai_feedback = db.Column(db.Text, nullable=True)
    rank = db.Column(db.Integer, nullable=True)
    ranked_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'candidate_id': self.candidate_id,
            'job_id': self.job_id,
            'total_score': round(self.total_score, 1),
            'skills_score': round(self.skills_score, 1),
            'experience_score': round(self.experience_score, 1),
            'education_score': round(self.education_score, 1),
            'keyword_score': round(self.keyword_score, 1),
            'matched_skills': self.matched_skills or [],
            'missing_skills': self.missing_skills or [],
            'strengths': self.strengths or [],
            'ai_feedback': self.ai_feedback,
            'rank': self.rank,
            'ranked_at': self.ranked_at.isoformat()
        }
