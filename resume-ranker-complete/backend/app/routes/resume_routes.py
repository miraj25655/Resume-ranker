"""
Resume API routes — upload, analyze, rank, export.
These are the core endpoints the frontend calls.
"""

import os
import uuid
from flask import Blueprint, request, jsonify, send_file, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from werkzeug.utils import secure_filename

from ..extensions import db
from ..models.user import User
from ..models.resume import Resume, AnalysisSession
from ..services.parser import extract_text
from ..services.report_gen import generate_pdf_report

resume_bp = Blueprint("resume", __name__)

# Global NLP engine instance (lazy-loaded)
_nlp_engine = None

def get_nlp_engine():
    global _nlp_engine
    if _nlp_engine is None:
        from ..services.nlp_engine import NLPEngine
        print("[ResumeRoutes] Initializing NLPEngine...")
        _nlp_engine = NLPEngine()
    return _nlp_engine


def allowed_file(filename: str) -> bool:
    """Check if the uploaded file has an allowed extension."""
    allowed = current_app.config.get("ALLOWED_EXTENSIONS", {"pdf", "docx"})
    return "." in filename and filename.rsplit(".", 1)[1].lower() in allowed


# ─────────────────────────────────────────────────────────────────────────────
# POST /api/upload-resume
# ─────────────────────────────────────────────────────────────────────────────
@resume_bp.route("/upload-resume", methods=["POST"])
@jwt_required()
def upload_resume():
    """
    Upload one or more resume files (PDF/DOCX).
    Form fields:
      - files[]: multipart file uploads
      - job_title: optional job title string
      - job_description: the JD text

    Returns: { session_id, resumes: [{ id, filename }] }
    """
    user_id = int(get_jwt_identity())

    # Validate JD
    job_description = request.form.get("job_description", "").strip()
    if not job_description:
        return jsonify({"error": "job_description is required"}), 400

    job_title = request.form.get("job_title", "").strip()
    files = request.files.getlist("files[]")

    if not files or all(f.filename == "" for f in files):
        return jsonify({"error": "At least one file is required"}), 400

    # Create a new analysis session
    session = AnalysisSession(
        user_id=user_id,
        job_title=job_title or "Untitled Position",
        job_description=job_description,
        status="pending",
    )
    db.session.add(session)
    db.session.flush()  # Get session.id before commit

    upload_folder = current_app.config["UPLOAD_FOLDER"]
    uploaded = []

    for file in files:
        if not file or not allowed_file(file.filename):
            continue

        # Save file with a unique name to avoid collisions
        ext = file.filename.rsplit(".", 1)[1].lower()
        safe_name = f"{uuid.uuid4().hex}.{ext}"
        file_path = os.path.join(upload_folder, safe_name)
        file.save(file_path)

        # Create Resume record
        resume = Resume(
            session_id=session.id,
            filename=secure_filename(file.filename),
            file_path=file_path,
        )
        db.session.add(resume)
        db.session.flush()

        uploaded.append({"id": resume.id, "filename": resume.filename, "path": file_path})

    db.session.commit()

    return jsonify({
        "session_id": session.id,
        "resumes": [{"id": r["id"], "filename": r["filename"]} for r in uploaded],
        "message": f"{len(uploaded)} resume(s) uploaded successfully",
    }), 201


# ─────────────────────────────────────────────────────────────────────────────
# POST /api/analyze
# ─────────────────────────────────────────────────────────────────────────────
@resume_bp.route("/analyze", methods=["POST"])
@jwt_required()
def analyze():
    """
    Run AI scoring on all resumes in a session.
    Body: { session_id }
    Returns: { results: [resume_dict, ...] }

    AI Scoring Weights:
      - 40% Skills match (TF-IDF keyword overlap)
      - 30% Experience relevance (semantic similarity)
      - 10% Education match
      - 20% Overall semantic similarity (BERT embeddings)
    """
    data = request.get_json()
    session_id = data.get("session_id")
    if not session_id:
        return jsonify({"error": "session_id is required"}), 400

    session = AnalysisSession.query.get(session_id)
    if not session:
        return jsonify({"error": "Session not found"}), 404

    session.status = "processing"
    db.session.commit()

    upload_folder = current_app.config["UPLOAD_FOLDER"]
    results = []

    try:
        for resume in session.resumes:
            # Step 1: Extract raw text from PDF/DOCX/CSV
            if not resume.file_path or not os.path.exists(resume.file_path):
                print(f"[Analyze] File not found for resume {resume.id}: {resume.file_path}")
                continue

            raw_text = extract_text(resume.file_path)
            if not raw_text:
                print(f"[Analyze] Could not extract text from {resume.file_path}")
                continue

            resume.raw_text = raw_text

            # Step 2: Run NLP extraction + scoring
            engine = get_nlp_engine()
            analysis = engine.analyze(raw_text, session.job_description)

            # Step 3: Store extracted entities
            resume.candidate_name = analysis.get("candidate_name", "")
            resume.candidate_email = analysis.get("candidate_email", "")
            resume.skills = analysis.get("skills", [])
            resume.experience = analysis.get("experience", [])
            resume.education = analysis.get("education", [])
            resume.keywords = analysis.get("keywords", [])
            resume.missing_skills = analysis.get("missing_skills", [])
            resume.suggestions = analysis.get("suggestions", [])

            # Step 4: Store individual scores
            resume.skills_score = analysis.get("skills_score", 0)
            resume.experience_score = analysis.get("experience_score", 0)
            resume.education_score = analysis.get("education_score", 0)
            resume.semantic_score = analysis.get("semantic_score", 0)

            # Step 5: Compute weighted overall score (0–100)
            resume.overall_score = (
                0.40 * resume.skills_score
                + 0.30 * resume.experience_score
                + 0.10 * resume.education_score
                + 0.20 * resume.semantic_score
            )

            results.append(resume)

        # Step 6: Rank by overall score descending
        results.sort(key=lambda r: r.overall_score, reverse=True)
        for rank, resume in enumerate(results, start=1):
            resume.rank = rank

        session.status = "done"
        db.session.commit()

    except Exception as e:
        session.status = "failed"
        db.session.commit()
        return jsonify({"error": f"Analysis failed: {str(e)}"}), 500

    return jsonify({"results": [r.to_dict() for r in results]}), 200


# ─────────────────────────────────────────────────────────────────────────────
# GET /api/rank/<session_id>
# ─────────────────────────────────────────────────────────────────────────────
@resume_bp.route("/rank/<int:session_id>", methods=["GET"])
@jwt_required()
def rank(session_id):
    """
    Retrieve ranked results for a completed session.
    Returns resumes ordered by rank ascending (rank 1 = best match).
    """
    session = AnalysisSession.query.get(session_id)
    if not session:
        return jsonify({"error": "Session not found"}), 404

    resumes = Resume.query.filter_by(session_id=session_id)\
        .order_by(Resume.rank.asc()).all()

    return jsonify({
        "session": session.to_dict(),
        "results": [r.to_dict() for r in resumes],
    }), 200


# ─────────────────────────────────────────────────────────────────────────────
# GET /api/sessions
# ─────────────────────────────────────────────────────────────────────────────
@resume_bp.route("/sessions", methods=["GET"])
@jwt_required()
def list_sessions():
    """List all analysis sessions for the current user."""
    user_id = int(get_jwt_identity())
    sessions = AnalysisSession.query.filter_by(user_id=user_id)\
        .order_by(AnalysisSession.created_at.desc()).all()
    return jsonify({"sessions": [s.to_dict() for s in sessions]}), 200


# ─────────────────────────────────────────────────────────────────────────────
# GET /api/export/<session_id>
# ─────────────────────────────────────────────────────────────────────────────
@resume_bp.route("/export/<int:session_id>", methods=["GET"])
@jwt_required()
def export_report(session_id):
    """
    Generate and download a PDF ranking report for a session.
    Returns a PDF file as an attachment.
    """
    session = AnalysisSession.query.get(session_id)
    if not session:
        return jsonify({"error": "Session not found"}), 404

    resumes = Resume.query.filter_by(session_id=session_id)\
        .order_by(Resume.rank.asc()).all()

    try:
        # Generate PDF to a temp path
        pdf_path = generate_pdf_report(session, resumes)

        return send_file(
            pdf_path,
            as_attachment=True,
            download_name=f"ranking_report_session_{session_id}.pdf",
            mimetype="application/pdf",
        )
    except Exception as e:
        print(f"[Export] PDF generation error: {e}")
        return jsonify({"error": f"Failed to generate report: {str(e)}"}), 500
