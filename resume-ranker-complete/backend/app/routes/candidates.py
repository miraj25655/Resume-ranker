from flask import Blueprint, request, jsonify, send_file
import io
from flask_jwt_extended import jwt_required
from app.models import Candidate, Score
from app.services.exporter import export_to_csv, export_to_pdf
from app.models.job import Job

candidates_bp = Blueprint('candidates', __name__)


@candidates_bp.route('', methods=['GET'])
@jwt_required()
def list_candidates():
    """List candidates with filters: job_id, min_score, search, sort."""
    job_id = request.args.get('job_id', type=int)
    min_score = request.args.get('min_score', type=float, default=0)
    search = request.args.get('search', '').strip().lower()
    sort_by = request.args.get('sort', 'rank')  # rank, score, name
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)

    query = Candidate.query

    if job_id:
        query = query.filter_by(job_id=job_id)

    if search:
        query = query.filter(Candidate.name.ilike(f'%{search}%'))

    candidates = query.all()

    # Filter by min score and sort
    result = []
    for c in candidates:
        data = c.to_dict(include_score=True)
        score = data.get('score', {})
        total = score.get('total_score', 0) if score else 0
        if total >= min_score:
            result.append(data)

    if sort_by == 'score':
        result.sort(key=lambda x: x.get('score', {}).get('total_score', 0), reverse=True)
    elif sort_by == 'name':
        result.sort(key=lambda x: x.get('name', ''))
    else:
        result.sort(key=lambda x: x.get('score', {}).get('rank', 9999) if x.get('score') else 9999)

    # Paginate
    total_count = len(result)
    start = (page - 1) * per_page
    end = start + per_page
    paginated = result[start:end]

    return jsonify({
        'candidates': paginated,
        'total': total_count,
        'page': page,
        'per_page': per_page,
        'pages': (total_count + per_page - 1) // per_page
    }), 200


@candidates_bp.route('/<int:candidate_id>', methods=['GET'])
@jwt_required()
def get_candidate(candidate_id):
    candidate = Candidate.query.get_or_404(candidate_id)
    return jsonify({'candidate': candidate.to_dict(include_score=True)}), 200


@candidates_bp.route('/<int:candidate_id>', methods=['DELETE'])
@jwt_required()
def delete_candidate(candidate_id):
    candidate = Candidate.query.get_or_404(candidate_id)
    from app.extensions import db
    db.session.delete(candidate)
    db.session.commit()
    return jsonify({'message': 'Candidate deleted'}), 200


@candidates_bp.route('/export', methods=['GET'])
@jwt_required()
def export_candidates():
    """Export candidates as CSV or PDF."""
    job_id = request.args.get('job_id', type=int)
    fmt = request.args.get('format', 'csv').lower()

    query = Candidate.query
    if job_id:
        query = query.filter_by(job_id=job_id)

    candidates = query.all()
    data = []
    for c in candidates:
        d = c.to_dict(include_score=True)
        if c.resume:
            d['resume'] = c.resume.to_dict()
        data.append(d)

    # Sort by rank
    data.sort(key=lambda x: x.get('score', {}).get('rank', 9999) if x.get('score') else 9999)

    job_title = "All Jobs"
    if job_id:
        job = Job.query.get(job_id)
        if job:
            job_title = job.title

    if fmt == 'pdf':
        pdf_bytes = export_to_pdf(data, job_title)
        return send_file(
            io.BytesIO(pdf_bytes),
            mimetype='application/pdf',
            as_attachment=True,
            download_name=f'candidates_{job_id or "all"}.pdf'
        )
    else:
        csv_bytes = export_to_csv(data)
        return send_file(
            io.BytesIO(csv_bytes),
            mimetype='text/csv',
            as_attachment=True,
            download_name=f'candidates_{job_id or "all"}.csv'
        )
