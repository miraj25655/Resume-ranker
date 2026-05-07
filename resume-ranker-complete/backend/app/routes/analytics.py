from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from sqlalchemy import func
from app.models import Candidate, Score, Job, Resume

analytics_bp = Blueprint('analytics', __name__)


@analytics_bp.route('/overview', methods=['GET'])
@jwt_required()
def overview():
    """Dashboard overview stats."""
    job_id = request.args.get('job_id', type=int)

    total_candidates = Candidate.query.count()
    total_jobs = Job.query.filter_by(is_active=True).count()

    score_query = Score.query
    if job_id:
        score_query = score_query.filter_by(job_id=job_id)

    scores = score_query.all()
    avg_score = round(sum(s.total_score for s in scores) / len(scores), 1) if scores else 0
    top_candidates = sorted(scores, key=lambda s: s.total_score, reverse=True)[:5]

    top_data = []
    for s in top_candidates:
        c = Candidate.query.get(s.candidate_id)
        if c:
            top_data.append({
                'id': c.id,
                'name': c.name,
                'score': round(s.total_score, 1),
                'rank': s.rank,
                'matched_skills': s.matched_skills[:5] if s.matched_skills else []
            })

    return jsonify({
        'total_candidates': total_candidates,
        'total_jobs': total_jobs,
        'average_score': avg_score,
        'top_candidates': top_data,
        'scores_above_80': sum(1 for s in scores if s.total_score >= 80),
        'scores_above_60': sum(1 for s in scores if s.total_score >= 60),
    }), 200


@analytics_bp.route('/score-distribution', methods=['GET'])
@jwt_required()
def score_distribution():
    """Score histogram data for charts."""
    job_id = request.args.get('job_id', type=int)
    query = Score.query
    if job_id:
        query = query.filter_by(job_id=job_id)
    scores = query.all()

    buckets = {'0-20': 0, '21-40': 0, '41-60': 0, '61-80': 0, '81-100': 0}
    for s in scores:
        if s.total_score <= 20:
            buckets['0-20'] += 1
        elif s.total_score <= 40:
            buckets['21-40'] += 1
        elif s.total_score <= 60:
            buckets['41-60'] += 1
        elif s.total_score <= 80:
            buckets['61-80'] += 1
        else:
            buckets['81-100'] += 1

    return jsonify({
        'distribution': [
            {'range': k, 'count': v} for k, v in buckets.items()
        ]
    }), 200


@analytics_bp.route('/skill-gaps', methods=['GET'])
@jwt_required()
def skill_gaps():
    """Most common missing skills across all candidates."""
    job_id = request.args.get('job_id', type=int)
    query = Score.query
    if job_id:
        query = query.filter_by(job_id=job_id)
    scores = query.all()

    gap_counts = {}
    for s in scores:
        for skill in (s.missing_skills or []):
            gap_counts[skill] = gap_counts.get(skill, 0) + 1

    sorted_gaps = sorted(gap_counts.items(), key=lambda x: x[1], reverse=True)[:15]
    return jsonify({
        'skill_gaps': [{'skill': k, 'count': v} for k, v in sorted_gaps]
    }), 200


@analytics_bp.route('/education-breakdown', methods=['GET'])
@jwt_required()
def education_breakdown():
    """Education level distribution for pie chart."""
    job_id = request.args.get('job_id', type=int)
    query = Resume.query
    if job_id:
        from app.models import Candidate
        query = query.join(Candidate).filter(Candidate.job_id == job_id)

    resumes = query.all()
    breakdown = {}
    for r in resumes:
        lvl = r.education_level or 'Not Specified'
        breakdown[lvl] = breakdown.get(lvl, 0) + 1

    return jsonify({
        'education': [{'level': k, 'count': v} for k, v in breakdown.items()]
    }), 200


@analytics_bp.route('/score-factors', methods=['GET'])
@jwt_required()
def score_factors():
    """Average score per factor for bar chart."""
    job_id = request.args.get('job_id', type=int)
    query = Score.query
    if job_id:
        query = query.filter_by(job_id=job_id)
    scores = query.all()

    if not scores:
        return jsonify({'factors': []}), 200

    n = len(scores)
    return jsonify({
        'factors': [
            {'factor': 'Skills Match', 'avg': round(sum(s.skills_score for s in scores) / n, 1)},
            {'factor': 'Experience', 'avg': round(sum(s.experience_score for s in scores) / n, 1)},
            {'factor': 'Education', 'avg': round(sum(s.education_score for s in scores) / n, 1)},
            {'factor': 'Keywords', 'avg': round(sum(s.keyword_score for s in scores) / n, 1)},
        ]
    }), 200
