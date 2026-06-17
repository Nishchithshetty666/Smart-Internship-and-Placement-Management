import re

TECH_KEYWORDS = {
    'programming_languages': ['python', 'java', 'javascript', 'c++', 'c#', 'ruby', 'go', 'rust', 'swift', 'kotlin', 'php', 'typescript', 'r', 'scala', 'matlab'],
    'web_frameworks': ['flask', 'django', 'react', 'angular', 'vue', 'node.js', 'express', 'spring', 'asp.net', 'laravel', 'fastapi', 'nextjs'],
    'databases': ['mysql', 'postgresql', 'mongodb', 'sqlite', 'redis', 'oracle', 'sql server', 'dynamodb', 'cassandra', 'elasticsearch'],
    'cloud': ['aws', 'azure', 'gcp', 'docker', 'kubernetes', 'terraform', 'ci/cd', 'devops', 'heroku', 'vercel'],
    'data_science': ['machine learning', 'deep learning', 'tensorflow', 'pytorch', 'scikit-learn', 'pandas', 'numpy', 'data analysis', 'nlp', 'computer vision'],
    'soft_skills': ['leadership', 'communication', 'teamwork', 'problem solving', 'agile', 'scrum', 'project management'],
    'tools': ['git', 'github', 'gitlab', 'jira', 'linux', 'bash', 'postman', 'swagger', 'figma', 'photoshop'],
}


def extract_keywords_from_resume(resume_text):
    """Extract keywords from resume text."""
    resume_lower = resume_text.lower()
    found_keywords = {}
    
    for category, keywords in TECH_KEYWORDS.items():
        found = [kw for kw in keywords if re.search(r'\b' + re.escape(kw) + r'\b', resume_lower)]
        if found:
            found_keywords[category] = found
    
    return found_keywords


def filter_resumes_by_keywords(applications, required_keywords):
    """
    Filter applications based on keyword matches.
    Returns list of (application, score, matched_keywords) tuples.
    """
    required_lower = [kw.strip().lower() for kw in required_keywords if kw.strip()]
    results = []
    
    for app in applications:
        resume_text = (app.student.skills or '').lower()
        matched = [kw for kw in required_lower if re.search(r'\b' + re.escape(kw) + r'\b', resume_text)]
        score = (len(matched) / len(required_lower) * 100) if required_lower else 0
        results.append({
            'application': app,
            'score': round(score, 1),
            'matched_keywords': matched,
            'missing_keywords': [kw for kw in required_lower if kw not in matched]
        })
    
    # Sort by score descending
    results.sort(key=lambda x: x['score'], reverse=True)
    return results


def calculate_job_match_score(student_skills, job_requirements):
    """Calculate how well a student matches a job."""
    if not student_skills or not job_requirements:
        return 0
    
    skills_lower = student_skills.lower()
    requirements = [r.strip().lower() for r in job_requirements.split(',') if r.strip()]
    
    if not requirements:
        return 0
    
    matched = sum(1 for req in requirements if re.search(r'\b' + re.escape(req) + r'\b', skills_lower))
    return round((matched / len(requirements)) * 100, 1)
