import os
import uuid
import logging
from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from werkzeug.utils import secure_filename
from app.extensions import db
from app.models import Candidate, Resume, Score, Job
from app.services.parser import parse_resume
from app.services.nlp import extract_skills
from app.services.scorer import score_resume
from app.services.ai_feedback import generate_ai_feedback

logger = logging.getLogger(__name__)
resumes_bp = Blueprint('resumes', __name__)

ALLOWED_EXTENSIONS = {'pdf', 'docx'}


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


@resumes_bp.route('/upload', methods=['POST'])
@jwt_required()
def upload_resumes():
    """
    Upload one or more resumes and score against a job description.
    Form data: files (multiple), job_id
    """
    if 'files' not in request.files:
        return jsonify({'error': 'No files provided'}), 400

    job_id = request.form.get('job_id')
    if not job_id:
        return jsonify({'error': 'job_id is required'}), 400

    job = Job.query.get(job_id)
    if not job:
        return jsonify({'error': 'Job not found'}), 404

    files = request.files.getlist('files')
    if not files:
        return jsonify({'error': 'No files selected'}), 400

    upload_folder = current_app.config['UPLOAD_FOLDER']
    os.makedirs(upload_folder, exist_ok=True)

    results = []
    errors = []

    for file in files:
        if not file or not file.filename:
            continue
        if not allowed_file(file.filename):
            errors.append({'file': file.filename, 'error': 'Unsupported file type. Use PDF or DOCX.'})
            continue

        try:
            # Save file
            ext = file.filename.rsplit('.', 1)[1].lower()
            unique_name = f"{uuid.uuid4().hex}.{ext}"
            file_path = os.path.join(upload_folder, unique_name)
            file.save(file_path)

            # Parse resume
            parsed = parse_resume(file_path)
            raw_text = parsed['raw_text']
            extracted_skills = extract_skills(raw_text)

            # Create candidate
            candidate = Candidate(
                name=parsed['name'] or secure_filename(file.filename).replace('.pdf', '').replace('.docx', ''),
                email=parsed['email'],
                phone=parsed['phone'],
                job_id=int(job_id)
            )
            db.session.add(candidate)
            db.session.flush()

            # Create resume record
            resume = Resume(
                candidate_id=candidate.id,
                filename=file.filename,
                file_path=file_path,
                raw_text=raw_text,
                extracted_skills=extracted_skills,
                experience_years=parsed['experience_years'],
                education_level=parsed['education_level'],
            )
            db.session.add(resume)
            db.session.flush()

            # Score resume
            resume_data = {
                'raw_text': raw_text,
                'extracted_skills': extracted_skills,
                'experience_years': parsed['experience_years'],
                'education_level': parsed['education_level'],
            }
            job_data = {
                'description': job.description,
                'requirements': job.requirements,
                'required_skills': job.required_skills,
                'required_experience': job.required_experience,
                'required_education': job.required_education,
            }
            score_data = score_resume(resume_data, job_data)

            # Generate AI feedback
            feedback = generate_ai_feedback(
                candidate_name=candidate.name,
                job_title=job.title,
                total_score=score_data['total_score'],
                matched_skills=score_data['matched_skills'],
                missing_skills=score_data['missing_skills'],
                education_level=parsed['education_level'],
                experience_years=parsed['experience_years'],
                strengths=score_data['strengths']
            )

            # Create score record
            score = Score(
                candidate_id=candidate.id,
                job_id=int(job_id),
                total_score=score_data['total_score'],
                skills_score=score_data['skills_score'],
                experience_score=score_data['experience_score'],
                education_score=score_data['education_score'],
                keyword_score=score_data['keyword_score'],
                matched_skills=score_data['matched_skills'],
                missing_skills=score_data['missing_skills'],
                strengths=score_data['strengths'],
                ai_feedback=feedback,
            )
            db.session.add(score)
            db.session.commit()

            results.append(candidate.to_dict(include_score=True))

        except Exception as e:
            db.session.rollback()
            logger.error(f"Error processing {file.filename}: {e}", exc_info=True)
            errors.append({'file': file.filename, 'error': str(e)})

    # Re-rank all candidates for this job
    _rerank_candidates(int(job_id))

    return jsonify({
        'processed': len(results),
        'errors': errors,
        'candidates': results
    }), 200


def _rerank_candidates(job_id: int):
    """Re-rank all candidates for a job by total score."""
    scores = Score.query.filter_by(job_id=job_id).order_by(Score.total_score.desc()).all()
    for rank, s in enumerate(scores, start=1):
        s.rank = rank
    db.session.commit()


@resumes_bp.route('', methods=['GET'])
@jwt_required()
def list_resumes():
    job_id = request.args.get('job_id')
    query = Resume.query
    if job_id:
        query = query.join(Candidate).filter(Candidate.job_id == int(job_id))
    resumes = query.all()
    return jsonify({'resumes': [r.to_dict() for r in resumes]}), 200


@resumes_bp.route('/<int:resume_id>', methods=['GET'])
@jwt_required()
def get_resume(resume_id):
    resume = Resume.query.get_or_404(resume_id)
    return jsonify({'resume': resume.to_dict()}), 200
