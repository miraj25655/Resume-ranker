import os
import logging
from openai import OpenAI

logger = logging.getLogger(__name__)

_client = None


def get_client():
    global _client
    if _client is None:
        api_key = os.environ.get('OPENAI_API_KEY', '')
        if api_key and api_key != 'your-openai-api-key-here':
            _client = OpenAI(api_key=api_key)
    return _client


def generate_ai_feedback(
    candidate_name: str,
    job_title: str,
    total_score: float,
    matched_skills: list,
    missing_skills: list,
    education_level: str,
    experience_years: float,
    strengths: list
) -> str:
    """
    Generate AI feedback for a candidate using OpenAI GPT.
    Falls back to a template-based feedback if OpenAI is unavailable.
    """
    client = get_client()

    if client:
        try:
            prompt = f"""You are an expert HR recruiter. Analyze this candidate for the role of "{job_title}" and provide professional, concise feedback (3-4 sentences).

Candidate: {candidate_name}
Match Score: {total_score:.1f}%
Matched Skills: {', '.join(matched_skills[:10]) if matched_skills else 'None'}
Missing Skills: {', '.join(missing_skills[:10]) if missing_skills else 'None'}
Education: {education_level}
Experience: {experience_years} years
Strengths: {', '.join(strengths) if strengths else 'None identified'}

Provide specific, actionable feedback. Be encouraging but honest. Mention top strengths and key skill gaps."""

            response = client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=200,
                temperature=0.7
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.warning(f"OpenAI feedback generation failed: {e}")

    # Template-based fallback
    return _template_feedback(
        candidate_name, job_title, total_score,
        matched_skills, missing_skills, education_level,
        experience_years, strengths
    )


def _template_feedback(
    name, job_title, score, matched, missing,
    education, experience, strengths
) -> str:
    """Generate structured template feedback when OpenAI is unavailable."""
    if score >= 80:
        opening = f"{name} is an excellent candidate for {job_title} with a strong match score of {score:.1f}%."
    elif score >= 60:
        opening = f"{name} shows good potential for the {job_title} role with a match score of {score:.1f}%."
    elif score >= 40:
        opening = f"{name} partially meets the requirements for {job_title} with a match score of {score:.1f}%."
    else:
        opening = f"{name} may need additional development for the {job_title} role, scoring {score:.1f}%."

    strength_text = ""
    if strengths:
        strength_text = f" Key strengths include: {', '.join(strengths)}."

    skill_text = ""
    if matched:
        skill_text += f" Demonstrated skills in {', '.join(matched[:5])}."
    if missing:
        skill_text += f" To improve, focus on developing: {', '.join(missing[:5])}."

    edu_exp = f" The candidate holds a {education} and brings {experience:.1f} years of relevant experience."

    return opening + strength_text + skill_text + edu_exp
