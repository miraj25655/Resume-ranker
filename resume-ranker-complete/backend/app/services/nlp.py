import re
import logging
from typing import List, Set

logger = logging.getLogger(__name__)

# Comprehensive skill dictionary
TECH_SKILLS = {
    # Programming Languages
    'python', 'javascript', 'typescript', 'java', 'c++', 'c#', 'go', 'rust',
    'ruby', 'php', 'swift', 'kotlin', 'scala', 'r', 'matlab', 'bash', 'shell',
    # Web
    'html', 'css', 'react', 'next.js', 'vue', 'angular', 'svelte', 'node.js',
    'express', 'django', 'flask', 'fastapi', 'spring', 'laravel', 'rails',
    'graphql', 'rest', 'restful', 'tailwind', 'bootstrap', 'sass',
    # Data / AI / ML
    'machine learning', 'deep learning', 'nlp', 'computer vision', 'tensorflow',
    'pytorch', 'keras', 'scikit-learn', 'pandas', 'numpy', 'matplotlib',
    'seaborn', 'jupyter', 'transformers', 'bert', 'gpt', 'openai', 'langchain',
    'hugging face', 'opencv', 'spark', 'hadoop',
    # Databases
    'sql', 'mysql', 'postgresql', 'mongodb', 'redis', 'sqlite', 'oracle',
    'dynamodb', 'elasticsearch', 'firebase', 'supabase',
    # Cloud / DevOps
    'aws', 'azure', 'gcp', 'docker', 'kubernetes', 'terraform', 'ansible',
    'jenkins', 'github actions', 'ci/cd', 'linux', 'nginx', 'apache',
    # Tools
    'git', 'github', 'gitlab', 'jira', 'confluence', 'figma', 'postman',
    'vscode', 'intellij',
    # Soft skills
    'communication', 'leadership', 'teamwork', 'problem solving', 'agile',
    'scrum', 'project management', 'time management',
}

EDUCATION_LEVELS = {
    'phd': 5, 'doctorate': 5, 'ph.d': 5,
    "master's": 4, 'masters': 4, 'msc': 4, 'mba': 4, 'm.tech': 4,
    "bachelor's": 3, 'bachelors': 3, 'bsc': 3, 'b.tech': 3, 'bca': 3,
    'diploma': 2, 'associate': 2,
    'high school': 1
}


def extract_skills(text: str, skill_set: Set[str] = None) -> List[str]:
    """
    Extract skills from text using keyword matching.
    Returns sorted list of found skills.
    """
    if skill_set is None:
        skill_set = TECH_SKILLS

    text_lower = text.lower()
    found_skills = set()

    for skill in skill_set:
        # Use word boundary matching for short skills
        if len(skill) <= 3:
            pattern = r'\b' + re.escape(skill) + r'\b'
        else:
            pattern = re.escape(skill)
        if re.search(pattern, text_lower):
            found_skills.add(skill)

    return sorted(list(found_skills))


def extract_skills_from_jd(jd_text: str) -> List[str]:
    """Extract required skills from job description."""
    return extract_skills(jd_text, TECH_SKILLS)


def compute_skill_match(resume_skills: List[str], jd_skills: List[str]) -> dict:
    """
    Compute skill match statistics between resume and JD.
    Returns match percentage, matched skills, and missing skills.
    """
    if not jd_skills:
        return {'score': 100.0, 'matched': [], 'missing': []}

    resume_set = set(s.lower() for s in resume_skills)
    jd_set = set(s.lower() for s in jd_skills)

    matched = list(resume_set & jd_set)
    missing = list(jd_set - resume_set)
    score = (len(matched) / len(jd_set)) * 100 if jd_set else 0

    return {
        'score': min(score, 100.0),
        'matched': sorted(matched),
        'missing': sorted(missing)
    }


def get_education_score(education_level: str, required_education: str = None) -> float:
    """Score education level. Returns 0-100."""
    level_score_map = {
        'PhD / Doctorate': 100.0,
        "Master's Degree": 85.0,
        "Bachelor's Degree": 70.0,
        'Diploma / Associate': 50.0,
        'High School': 30.0,
        'Not Specified': 20.0
    }
    return level_score_map.get(education_level, 20.0)


def get_experience_score(candidate_years: float, required_years: float) -> float:
    """Score experience years against requirement. Returns 0-100."""
    if required_years <= 0:
        return 80.0  # No requirement, decent score
    if candidate_years >= required_years:
        # Bonus for extra experience, capped at 100
        bonus = min((candidate_years - required_years) * 5, 20)
        return min(80.0 + bonus, 100.0)
    else:
        ratio = candidate_years / required_years
        return round(ratio * 80.0, 1)
