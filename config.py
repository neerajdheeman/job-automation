"""
config.py - Configuration for Job Automation
Resume skills, target roles, locations, aur Sheet config yahan define hai
(Resume skills, target roles, locations, and Sheet config are defined here)
"""

# ============================================================
# Resume-based keywords for matching
# Apne resume se skills nikali hain (Skills extracted from resume)
# ============================================================
RESUME_SKILLS: dict[str, list[str]] = {
    'technical': [
        'sql', 'python', 'pandas', 'numpy', 'scikit-learn', 'power bi', 'powerbi',
        'tableau', 'excel', 'pivot table', 'vlookup', 'macros', 'vba',
        'matplotlib', 'seaborn', 'git', 'etl', 'data visualization',
        'data quality', 'business intelligence', 'bi', 'ms sql server',
        'data modeling', 'data warehousing', 'data pipeline'
    ],
    'domain': [
        'brd', 'user stories', 'agile', 'scrum', 'kpi', 'stakeholder',
        'business intelligence', 'data governance', 'predictive modeling',
        'process optimization', 'requirement gathering', 'functional requirements',
        'business requirements', 'data-driven', 'reporting', 'dashboard',
        'cross-functional', 'analytics'
    ]
}

# ============================================================
# Target job titles - In roles ko search karenge (Will search for these roles)
# ============================================================
TARGET_TITLES: list[str] = [
    'business analyst',
    'data analyst',
    'bi analyst',
    'business intelligence analyst',
    'data science analyst',
    'analytics'
]

# ============================================================
# Location preferences with priority & bonus score
# Priority: 1 = sabse zyada pasand, score = match bonus points
# (Priority: 1 = most preferred, score = match bonus points)
# ============================================================
LOCATIONS: dict[str, dict] = {
    'remote': {
        'aliases': ['remote', 'work from home', 'wfh', 'anywhere'],
        'priority': 1,
        'score': 20
    },
    'lucknow': {
        'aliases': ['lucknow'],
        'priority': 2,
        'score': 15
    },
    'delhi_ncr': {
        'aliases': [
            'delhi', 'ncr', 'noida', 'gurgaon', 'gurugram',
            'ghaziabad', 'faridabad', 'greater noida', 'delhi ncr', 'new delhi'
        ],
        'priority': 3,
        'score': 10
    },
}

# ============================================================
# Search parameters
# ============================================================
EXPERIENCE_YEARS: int = 3          # Apna experience level (Your experience level)
MAX_JOBS_PER_SOURCE: int = 50      # Har source se max kitni jobs leni hain (Max jobs per source)
FRESHNESS_DAYS: int = 1            # Sirf last 24 hours ki jobs (Only last 24 hours)

# ============================================================
# Google Sheet config
# ============================================================
SHEET_ID: str = '16nVB2YIWyYgEiNu7nvhLbiyv0zlNojayuct4lfnzT1g'

# Sheet ke column headers (Sheet column headers)
SHEET_HEADERS: list[str] = [
    'Date Found', 'Job Title', 'Company', 'Location', 'Salary',
    'Experience', 'Match Score', 'Skills Matched', 'Source',
    'Apply Link', 'Status'
]
