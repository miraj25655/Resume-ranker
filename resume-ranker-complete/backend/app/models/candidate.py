from datetime import datetime
from app.extensions import db

class Candidate(db.Model):
    __tablename__ = 'candidates'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    email = db.Column(db.String(200), nullable=True)
    phone = db.Column(db.String(50), nullable=True)
    job_id = db.Column(db.Integer, db.ForeignKey('jobs.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    resume = db.relationship('Resume', backref='candidate', uselist=False, cascade='all, delete-orphan')
    score = db.relationship('Score', backref='candidate', uselist=False, cascade='all, delete-orphan')

    def to_dict(self, include_score=True):
        data = {
            'id': self.id,
            'name': self.name,
            'email': self.email,
            'phone': self.phone,
            'job_id': self.job_id,
            'created_at': self.created_at.isoformat(),
        }
        if include_score and self.score:
            data['score'] = self.score.to_dict()
        if self.resume:
            data['resume'] = {
                'id': self.resume.id,
                'filename': self.resume.filename,
                'extracted_skills': self.resume.extracted_skills,
                'experience_years': self.resume.experience_years,
                'education_level': self.resume.education_level,
            }
        return data
