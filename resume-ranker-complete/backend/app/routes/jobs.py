from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.extensions import db
from app.models.job import Job
from app.models.user import User
from app.services.nlp import extract_skills_from_jd

jobs_bp = Blueprint('jobs', __name__)


@jobs_bp.route('', methods=['GET'])
@jwt_required()
def list_jobs():
    jobs = Job.query.filter_by(is_active=True).order_by(Job.created_at.desc()).all()
    return jsonify({'jobs': [j.to_dict() for j in jobs]}), 200


@jobs_bp.route('', methods=['POST'])
@jwt_required()
def create_job():
    user_id = int(get_jwt_identity())
    data = request.get_json()

    if not data or not all(k in data for k in ['title', 'description']):
        return jsonify({'error': 'Title and description are required'}), 400

    # Auto-extract skills from JD
    full_text = data['description'] + ' ' + data.get('requirements', '')
    required_skills = extract_skills_from_jd(full_text)

    job = Job(
        title=data['title'],
        description=data['description'],
        requirements=data.get('requirements', ''),
        required_skills=required_skills,
        required_experience=float(data.get('required_experience', 0)),
        required_education=data.get('required_education', ''),
        created_by=user_id
    )
    db.session.add(job)
    db.session.commit()
    return jsonify({'job': job.to_dict()}), 201


@jobs_bp.route('/<int:job_id>', methods=['GET'])
@jwt_required()
def get_job(job_id):
    job = Job.query.get_or_404(job_id)
    return jsonify({'job': job.to_dict()}), 200


@jobs_bp.route('/<int:job_id>', methods=['PUT'])
@jwt_required()
def update_job(job_id):
    user_id = int(get_jwt_identity())
    job = Job.query.get_or_404(job_id)
    user = User.query.get(user_id)

    if job.created_by != user_id and user.role != 'admin':
        return jsonify({'error': 'Unauthorized'}), 403

    data = request.get_json()
    if 'title' in data:
        job.title = data['title']
    if 'description' in data:
        job.description = data['description']
    if 'requirements' in data:
        job.requirements = data['requirements']
    if 'required_experience' in data:
        job.required_experience = float(data['required_experience'])
    if 'required_education' in data:
        job.required_education = data['required_education']

    # Re-extract skills
    full_text = job.description + ' ' + (job.requirements or '')
    job.required_skills = extract_skills_from_jd(full_text)

    db.session.commit()
    return jsonify({'job': job.to_dict()}), 200


@jobs_bp.route('/<int:job_id>', methods=['DELETE'])
@jwt_required()
def delete_job(job_id):
    user_id = int(get_jwt_identity())
    job = Job.query.get_or_404(job_id)
    user = User.query.get(user_id)
    if job.created_by != user_id and user.role != 'admin':
        return jsonify({'error': 'Unauthorized'}), 403
    job.is_active = False
    db.session.commit()
    return jsonify({'message': 'Job archived'}), 200
