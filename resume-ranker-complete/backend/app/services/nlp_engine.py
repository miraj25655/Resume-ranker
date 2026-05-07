"""
NLP Engine — Core AI scoring service.

Pipeline:
  1. Extract entities (name, email, skills, experience, education) via spaCy
  2. Extract TF-IDF keywords from resume text
  3. Compute skills match score (keyword overlap with JD)
  4. Compute semantic similarity score (BERT sentence embeddings + cosine similarity)
  5. Estimate experience and education scores via heuristics
  6. Identify missing skills and generate improvement suggestions

Weights (applied in resume_routes.py):
  Skills       40%
  Experience   30%
  Education    10%
  Semantic     20%
"""

import re
import numpy as np
from typing import Any

import spacy
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sentence_transformers import SentenceTransformer


# ── Common tech skills vocabulary ─────────────────────────────────────────────
TECH_SKILLS = {
    "python", "java", "javascript", "typescript", "c++", "c#", "go", "rust",
    "ruby", "php", "swift", "kotlin", "r", "scala", "matlab",
    "react", "next.js", "angular", "vue", "node.js", "express", "django",
    "flask", "fastapi", "spring", "laravel",
    "sql", "mysql", "postgresql", "mongodb", "redis", "elasticsearch", "sqlite", "mariadb", "oracle", "nosql",
    "docker", "kubernetes", "aws", "gcp", "azure", "terraform", "ansible", "terraform", "helm",
    "git", "ci/cd", "jenkins", "github actions", "gitlab", "bitbucket",
    "machine learning", "deep learning", "nlp", "computer vision", "ai", "artificial intelligence",
    "tensorflow", "pytorch", "scikit-learn", "keras", "pandas", "numpy", "matplotlib", "seaborn",
    "data analysis", "data science", "statistics", "tableau", "power bi",
    "html", "css", "tailwind", "sass", "graphql", "rest api", "json", "xml",
    "linux", "bash", "shell scripting", "unix", "ubuntu", "debian", "centos",
    "agile", "scrum", "jira", "communication", "leadership", "teamwork", "management", "problem solving",
    "devops", "cloud", "security", "testing", "qa", "automation", "unit testing"
}

EDUCATION_KEYWORDS = {
    "bachelor", "master", "phd", "b.sc", "m.sc", "b.tech", "m.tech",
    "b.e", "m.e", "bca", "mca", "mba", "bs", "ms", "degree", "diploma",
    "computer science", "information technology", "software engineering",
    "data science", "electrical", "mechanical", "mathematics",
}


class NLPEngine:
    """
    Singleton-style NLP engine.
    Models are loaded once at startup to avoid repeated cold starts.
    """

    def __init__(self):
        print("[NLP] Loading spaCy model...")
        try:
            self.nlp = spacy.load("en_core_web_sm")
        except OSError:
            # If model not downloaded, pull it inline
            import subprocess, sys
            subprocess.run([sys.executable, "-m", "spacy", "download", "en_core_web_sm"], check=True)
            self.nlp = spacy.load("en_core_web_sm")

        print("[NLP] Loading sentence-transformers (all-MiniLM-L6-v2)...")
        self.sbert = SentenceTransformer("all-MiniLM-L6-v2")

        # TF-IDF vectorizer is fitted on demand per request
        self.tfidf = TfidfVectorizer(
            stop_words="english",
            ngram_range=(1, 2),
            max_features=5000,
        )

        print("[NLP] Engine ready.")

    # ──────────────────────────────────────────────────────────────────────────
    # Public interface
    # ──────────────────────────────────────────────────────────────────────────

    def analyze(self, resume_text: str, job_description: str) -> dict[str, Any]:
        """
        Full analysis pipeline for one resume against a job description.

        Args:
            resume_text: Raw text extracted from the resume.
            job_description: Raw job description text.

        Returns:
            Dictionary with all extracted entities and computed scores.
        """
        # 1. Entity extraction via spaCy
        name = self._extract_name(resume_text)
        email = self._extract_email(resume_text)
        skills = self._extract_skills(resume_text)
        experience = self._extract_experience(resume_text)
        education = self._extract_education(resume_text)
        keywords = self._extract_tfidf_keywords(resume_text)

        # 2. JD skills extraction for comparison
        jd_skills = self._extract_skills(job_description)
        jd_keywords = self._extract_tfidf_keywords(job_description)

        # 3. Compute individual scores (0–100 scale)
        skills_score = self._compute_skills_score(skills, jd_skills, jd_keywords)
        experience_score = self._compute_experience_score(experience, job_description)
        education_score = self._compute_education_score(education)
        semantic_score = self._compute_semantic_score(resume_text, job_description)

        # 4. Missing skills (in JD but not in resume)
        # If no JD skills detected, use JD keywords as skills
        effective_jd_skills = jd_skills if jd_skills else set(jd_keywords[:10])
        missing_skills = list(effective_jd_skills - skills)[:15]

        # 5. AI suggestions based on gaps
        suggestions = self._generate_suggestions(skills, jd_skills, experience, education)

        return {
            "candidate_name": name,
            "candidate_email": email,
            "skills": sorted(list(skills)),
            "experience": experience,
            "education": education,
            "keywords": keywords[:20],
            "skills_score": skills_score,
            "experience_score": experience_score,
            "education_score": education_score,
            "semantic_score": semantic_score,
            "missing_skills": sorted(missing_skills),
            "suggestions": suggestions,
        }

    # ──────────────────────────────────────────────────────────────────────────
    # Entity Extraction
    # ──────────────────────────────────────────────────────────────────────────

    def _extract_name(self, text: str) -> str:
        """
        Try to extract candidate name using spaCy NER.
        Falls back to the first capitalized line of the resume.
        """
        doc = self.nlp(text[:500])  # Only check first 500 chars (header)
        for ent in doc.ents:
            if ent.label_ == "PERSON":
                return ent.text.strip()

        # Fallback: first non-empty line that looks like a name
        for line in text.splitlines():
            line = line.strip()
            if line and len(line.split()) <= 4 and line[0].isupper():
                return line

        return "Unknown"

    def _extract_email(self, text: str) -> str:
        """Extract the first email address found in text using regex."""
        match = re.search(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", text)
        return match.group(0) if match else ""

    def _extract_skills(self, text: str) -> set[str]:
        """
        Match known tech skills against the text using case-insensitive search.
        Returns a set of found skill strings.
        """
        text_lower = text.lower()
        found = set()
        for skill in TECH_SKILLS:
            # Use word boundary matching for shorter skill names
            pattern = r"\b" + re.escape(skill) + r"\b"
            if re.search(pattern, text_lower):
                found.add(skill)
        return found

    def _extract_experience(self, text: str) -> list[str]:
        """
        Extract experience-related sentences/lines from the resume.
        Looks for lines containing year ranges or work-related keywords.
        """
        experience_lines = []
        # Match lines with year patterns like "2020 – 2023" or "Jan 2021 - Present"
        year_pattern = re.compile(
            r"(19|20)\d{2}\s*[-–—to]+\s*((19|20)\d{2}|present|current|now)",
            re.IGNORECASE,
        )
        work_keywords = {"engineer", "developer", "analyst", "manager", "intern",
                         "worked", "developed", "designed", "led", "built", "managed"}

        for line in text.splitlines():
            line = line.strip()
            if not line or len(line) < 10:
                continue
            if year_pattern.search(line) or any(kw in line.lower() for kw in work_keywords):
                experience_lines.append(line)

        return experience_lines[:10]  # Keep top 10 entries

    def _extract_education(self, text: str) -> list[str]:
        """
        Extract education-related lines using known degree keywords.
        """
        edu_lines = []
        for line in text.splitlines():
            line_lower = line.lower().strip()
            if any(kw in line_lower for kw in EDUCATION_KEYWORDS):
                if len(line.strip()) > 5:
                    edu_lines.append(line.strip())

        return edu_lines[:5]

    def _extract_tfidf_keywords(self, text: str) -> list[str]:
        """
        Use TF-IDF to identify the top keywords/phrases in the text.
        """
        try:
            tfidf_matrix = self.tfidf.fit_transform([text])
            feature_names = self.tfidf.get_feature_names_out()
            scores = tfidf_matrix.toarray()[0]
            top_indices = scores.argsort()[-30:][::-1]
            return [feature_names[i] for i in top_indices if scores[i] > 0]
        except Exception:
            return []

    # ──────────────────────────────────────────────────────────────────────────
    # Scoring Methods
    # ──────────────────────────────────────────────────────────────────────────

    def _compute_skills_score(
        self,
        resume_skills: set[str],
        jd_skills: set[str],
        jd_keywords: list[str],
    ) -> float:
        """
        Compute skills match score (0–100) using two approaches:
          a) Jaccard similarity between resume skills and JD skills sets.
          b) TF-IDF keyword overlap.
        Final = 70% Jaccard + 30% keyword overlap.
        """
        # a) Jaccard similarity
        if jd_skills:
            intersection = len(resume_skills & jd_skills)
            union = len(resume_skills | jd_skills)
            jaccard = (intersection / union) * 100 if union > 0 else 0.0
        else:
            jaccard = 50.0  # No JD skills to compare against

        # b) Keyword overlap
        jd_kw_set = set(jd_keywords)
        resume_kw_set = set(self._extract_tfidf_keywords(" ".join(resume_skills)))
        kw_overlap = len(resume_kw_set & jd_kw_set)
        kw_score = min(100.0, (kw_overlap / max(len(jd_kw_set), 1)) * 100)

        return round(0.70 * jaccard + 0.30 * kw_score, 2)

    def _compute_experience_score(self, experience_lines: list[str], job_description: str) -> float:
        """
        Compute experience relevance (0–100).
        Uses semantic similarity between combined experience text and JD.
        If no experience found, returns a base score of 20.
        """
        if not experience_lines:
            return 20.0

        exp_text = " ".join(experience_lines)
        embeddings = self.sbert.encode([exp_text, job_description])
        sim = cosine_similarity([embeddings[0]], [embeddings[1]])[0][0]

        # Also factor in number of experience entries (more = higher base)
        length_bonus = min(10.0, len(experience_lines) * 2)
        return round(min(100.0, sim * 90 + length_bonus), 2)

    def _compute_education_score(self, education_lines: list[str]) -> float:
        """
        Simple heuristic education score (0–100) based on degree level.
        PhD=100, Master=85, Bachelor=70, Diploma=50, else 30.
        """
        if not education_lines:
            return 30.0

        combined = " ".join(education_lines).lower()

        if any(kw in combined for kw in ["phd", "ph.d", "doctorate"]):
            return 100.0
        elif any(kw in combined for kw in ["master", "m.sc", "m.tech", "mca", "ms", "mba"]):
            return 85.0
        elif any(kw in combined for kw in ["bachelor", "b.sc", "b.tech", "bca", "b.e", "bs", "degree"]):
            return 70.0
        elif "diploma" in combined:
            return 50.0
        else:
            return 40.0

    def _compute_semantic_score(self, resume_text: str, job_description: str) -> float:
        """
        Compute overall semantic similarity (0–100) between full resume
        and job description using BERT sentence embeddings.
        Cosine similarity is in [-1, 1], mapped to [0, 100].
        """
        # Truncate to first 512 tokens worth of text for speed
        resume_snippet = resume_text[:2000]
        jd_snippet = job_description[:1000]

        embeddings = self.sbert.encode([resume_snippet, jd_snippet])
        sim = cosine_similarity([embeddings[0]], [embeddings[1]])[0][0]

        # Map from [-1,1] → [0,100]
        score = (float(sim) + 1) / 2 * 100
        return round(score, 2)

    # ──────────────────────────────────────────────────────────────────────────
    # Suggestions Generator
    # ──────────────────────────────────────────────────────────────────────────

    def _generate_suggestions(
        self,
        resume_skills: set[str],
        jd_skills: set[str],
        experience: list[str],
        education: list[str],
    ) -> list[str]:
        """
        Generate actionable improvement suggestions based on skill gaps.
        """
        suggestions = []
        missing = jd_skills - resume_skills

        # Skill gap suggestions
        if missing:
            top_missing = sorted(list(missing))[:5]
            suggestions.append(
                f"Add these in-demand skills to your resume: {', '.join(top_missing)}."
            )

        # Experience suggestions
        if len(experience) < 3:
            suggestions.append(
                "Expand your experience section with quantifiable achievements "
                "(e.g., 'Reduced load time by 30%')."
            )

        # Education suggestions
        if not education:
            suggestions.append(
                "Add your educational background including degree, institution, and graduation year."
            )

        # General suggestions
        suggestions.extend([
            "Use action verbs (built, designed, led, optimized) to describe accomplishments.",
            "Include measurable results and metrics to strengthen impact statements.",
            "Tailor your skills section to mirror keywords from the job description.",
        ])

        return suggestions[:6]  # Return up to 6 suggestions
