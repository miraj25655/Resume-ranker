import logging
import os
from typing import List
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from app.services.nlp import (
    extract_skills, extract_skills_from_jd,
    compute_skill_match, get_education_score, get_experience_score
)

logger = logging.getLogger(__name__)

# Lazy-load sentence transformer to avoid slow startup
_sentence_model = None

def get_sentence_model():
    global _sentence_model
    if _sentence_model is None:
        try:
            from sentence_transformers import SentenceTransformer
            _sentence_model = SentenceTransformer('all-MiniLM-L6-v2')
            logger.info("Sentence transformer loaded.")
        except Exception as e:
            logger.warning(f"Could not load sentence transformer: {e}")
            _sentence_model = None
    return _sentence_model


def semantic_similarity(text1: str, text2: str) -> float:
    """Compute semantic similarity between two texts (0-100)."""
    model = get_sentence_model()
    if model:
        try:
            emb1 = model.encode([text1[:1000]])
            emb2 = model.encode([text2[:1000]])
            sim = cosine_similarity(emb1, emb2)[0][0]
            return float(sim) * 100
        except Exception as e:
            logger.warning(f"Semantic similarity error: {e}")

    # Fallback: TF-IDF cosine similarity
    try:
        vectorizer = TfidfVectorizer(stop_words='english', max_features=500)
        tfidf = vectorizer.fit_transform([text1, text2])
        sim = cosine_similarity(tfidf[0:1], tfidf[1:2])[0][0]
        return float(sim) * 100
    except Exception as e:
        logger.warning(f"TF-IDF fallback error: {e}")
        return 0.0


def keyword_score(resume_text: str, jd_text: str) -> float:
    """Compute keyword/context score using TF-IDF + semantic similarity."""
    tfidf_score = _tfidf_similarity(resume_text, jd_text)
    semantic = semantic_similarity(resume_text, jd_text)
    # Blend: 40% tfidf + 60% semantic
    return round(tfidf_score * 0.4 + semantic * 0.6, 1)


def _tfidf_similarity(text1: str, text2: str) -> float:
    """TF-IDF based cosine similarity."""
    try:
        vectorizer = TfidfVectorizer(stop_words='english', max_features=1000)
        tfidf = vectorizer.fit_transform([text1, text2])
        sim = cosine_similarity(tfidf[0:1], tfidf[1:2])[0][0]
        return float(sim) * 100
    except Exception:
        return 0.0


def score_resume(resume_data: dict, job_data: dict) -> dict:
    """
    Main scoring function. Returns full score breakdown.

    Weights:
        Skills Match:         40%
        Experience Relevance: 30%
        Education:            10%
        Keywords & Context:   20%
    """
    raw_text = resume_data.get('raw_text', '')
    jd_text = job_data.get('description', '') + ' ' + (job_data.get('requirements') or '')

    # 1. Skills score (40%)
    resume_skills = resume_data.get('extracted_skills', [])
    jd_skills = extract_skills_from_jd(jd_text)
    skill_result = compute_skill_match(resume_skills, jd_skills)
    skills_raw = skill_result['score']  # 0-100

    # 2. Experience score (30%)
    candidate_years = resume_data.get('experience_years', 0.0)
    required_years = job_data.get('required_experience', 0.0) or 0.0
    exp_raw = get_experience_score(candidate_years, required_years)

    # 3. Education score (10%)
    education_level = resume_data.get('education_level', 'Not Specified')
    required_edu = job_data.get('required_education', '')
    edu_raw = get_education_score(education_level, required_edu)

    # 4. Keyword/Context score (20%)
    kw_raw = keyword_score(raw_text, jd_text)

    # Weighted total
    total = (
        skills_raw * 0.40 +
        exp_raw * 0.30 +
        edu_raw * 0.10 +
        kw_raw * 0.20
    )
    total = min(round(total, 1), 100.0)

    # Strengths detection
    strengths = []
    if skills_raw >= 70:
        strengths.append('Strong skill alignment')
    if exp_raw >= 80:
        strengths.append('Excellent experience match')
    if edu_raw >= 80:
        strengths.append('Advanced education')
    if kw_raw >= 70:
        strengths.append('High keyword relevance')

    return {
        'total_score': total,
        'skills_score': round(skills_raw, 1),
        'experience_score': round(exp_raw, 1),
        'education_score': round(edu_raw, 1),
        'keyword_score': round(kw_raw, 1),
        'matched_skills': skill_result['matched'],
        'missing_skills': skill_result['missing'],
        'strengths': strengths,
    }
