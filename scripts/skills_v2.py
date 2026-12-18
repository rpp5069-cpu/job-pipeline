"""Word-boundary technical-skill extractor (v2), replacing plain substring matching.

Substring matching counted 'R' in any word containing the letter r, 'Go' in 'good',
'RAG' in 'storage', 'Excel' in 'excellent', 'Git' in 'digital', 'Scala' in 'scalable', etc.
"""
import re
SKILLS_EXTRACTOR_VERSION = 'skills-v2-word-boundary'
# Technical skill taxonomy (same list as the weekly notebook, CS_MBA_AI_USAJobs_Jooble_Master_Combiner_v3_Dashboard.ipynb)
SKILL_TAXONOMY = [
    'Python', 'R', 'SQL', 'Java', 'Scala', 'Go', 'JavaScript', 'TypeScript', 'C++', 'Rust', 'MATLAB',
    'Julia',
    'PyTorch', 'TensorFlow', 'Keras', 'Scikit-learn', 'XGBoost', 'LightGBM', 'Hugging Face', 'JAX', 'ONNX', 'LangChain',
    'Machine Learning', 'Deep Learning', 'NLP', 'Computer Vision', 'Reinforcement Learning', 'MLOps',
    'Feature Engineering', 'Model Deployment', 'A/B Testing', 'Large Language Models',
    'Generative AI', 'RAG', 'Prompt Engineering', 'Fine-tuning', 'RLHF',
    'Spark', 'Kafka', 'Airflow', 'dbt', 'Databricks', 'Snowflake', 'BigQuery', 'Redshift',
    'ETL', 'ELT', 'Data Warehouse', 'Data Lake', 'Delta Lake', 'Flink',
    'Tableau', 'Power BI', 'Looker', 'Qlik', 'Excel', 'Statistics', 'Pandas', 'NumPy',
    'Matplotlib', 'Seaborn', 'Plotly',
    'AWS', 'Azure', 'GCP', 'Docker', 'Kubernetes', 'Terraform', 'Helm', 'ArgoCD',
    'REST API', 'GraphQL', 'CI/CD', 'Git', 'Linux', 'Microservices', 'Cybersecurity', 'gRPC',
    'Financial Modeling', 'Six Sigma', 'Agile', 'Scrum', 'Project Management',
    'Strategic Planning', 'Business Intelligence', 'OKRs', 'Stakeholder Management',
]
# terms that are also ordinary English words (or names): match the capitalised form only
CASE_SENSITIVE = {'Rust', 'Spark', 'Excel', 'Helm', 'RAG', 'Git', 'ELT', 'ETL', 'JAX', 'Julia', 'Looker', 'Snowflake',
                  'Flink', 'Kafka', 'Airflow', 'Seaborn'}
B, E = r'(?<![A-Za-z0-9])', r'(?![A-Za-z0-9])'
R_PAT = re.compile(r"(?<![\w&/.'’+-])R(?![\w&/.'’+-])")             # standalone capital R, not R&D, R.N., S/R
R_CONTEXT = re.compile(r'\b(python|sas|stata|spss|matlab|sql|statistic\w*|rstudio|tidyverse|shiny)\b', re.I)
_NOT_GO_TO = r"(?![\w-])(?!\s+[Tt]o\b)"
GO_PAT = re.compile(r"\bGolang\b|(?:(?<=[,/(])|(?<=[,/(] ))Go" + _NOT_GO_TO + r"|(?<![\w-])Go(?=\s*[,/)])|(?<![\w-])Go(?= (?:programming|language|lang)\b)")

def _compile(tax):
    out = []
    for s in tax:
        if s in ('R', 'Go'): continue
        flags = 0 if s in CASE_SENSITIVE else re.I
        out.append((s, re.compile(B + re.escape(s) + r'(?:s)?' + E, flags)))   # allow plurals: REST APIs, Data Lakes
    return out

def make_extractor(tax):
    pats = _compile(tax)
    def extract_skills(title='', description=''):
        text = f'{title or ""} {description or ""}'
        found = [s for s, p in pats if p.search(text)]
        if 'R' in tax and R_PAT.search(text) and R_CONTEXT.search(text): found.append('R')
        if 'Go' in tax and GO_PAT.search(text): found.append('Go')
        return [s for s in tax if s in found]          # keep taxonomy order
    return extract_skills

# Terms whose substring matches were mostly false in the June-Dec 2026 releases (word-boundary/substring
# ratio < 0.9). Stored labels for these are recomputed; all other stored labels are kept, because older
# releases computed them on longer text than they stored.
RISKY = ['R', 'Go', 'Scala', 'Rust', 'Git', 'RAG', 'Excel', 'ELT', 'Helm', 'Spark', 'JAX', 'Flink', 'AWS', 'Agile', 'Airflow']

_RISKY_EXTRACT = None

def repair_stored(stored, title='', description=''):
    """Fix labels made by the old substring extractor without dropping ones the stored text can't re-confirm."""
    global _RISKY_EXTRACT
    if _RISKY_EXTRACT is None: _RISKY_EXTRACT = make_extractor(RISKY)
    strict = set(_RISKY_EXTRACT(title, description))
    return [s for s in stored if s not in RISKY] + [s for s in RISKY if s in strict]


_EXTRACT = None


def extract_skills(title='', description=''):
    """Technical skills from SKILL_TAXONOMY named in the title or description (word-boundary rules)."""
    global _EXTRACT
    if _EXTRACT is None: _EXTRACT = make_extractor(SKILL_TAXONOMY)
    return _EXTRACT(title, description)
