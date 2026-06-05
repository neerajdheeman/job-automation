"""
remotive_scraper.py - Remotive.com Job Scraper
Remote jobs ke liye FREE API - koi API key nahi chahiye!
(Free API for remote jobs - no API key needed!)

API: https://remotive.com/api/remote-jobs
Docs: https://remotive.com/api-documentation
Rate Limit: Reasonable use (no hard limit)
"""

import logging
import os
import sys
from typing import Optional
from datetime import datetime, timedelta

import requests

# Project imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from models import Job
from config import TARGET_TITLES, MAX_JOBS_PER_SOURCE

logger = logging.getLogger(__name__)

# ============================================================
# Constants
# ============================================================
REMOTIVE_URL = "https://remotive.com/api/remote-jobs"

# Remotive categories jo hamare roles se match karti hain
# (Remotive categories matching our target roles)
CATEGORY_MAP = {
    'business analyst': 'business',
    'data analyst': 'data',
    'data science analyst': 'data',
    'bi analyst': 'business',
    'business intelligence analyst': 'business',
    'analytics': 'data',
}


def _parse_job(job_data: dict) -> Optional[Job]:
    """
    Remotive API response se Job object banao
    (Create Job from Remotive API response)
    """
    try:
        title = job_data.get('title', '')
        if not title:
            return None

        # Check posting date freshness (last 7 days only)
        pub_date_str = job_data.get('publication_date', '')
        posted_date = ''
        if pub_date_str:
            try:
                # Format: "2024-01-15T10:30:00"
                dt = datetime.fromisoformat(pub_date_str.replace('Z', '+00:00'))
                if dt.replace(tzinfo=None) < datetime.now() - timedelta(days=7):
                    return None  # Purani job skip karo (Skip old job)
                posted_date = dt.strftime('%d-%b-%Y')
            except (ValueError, TypeError):
                posted_date = pub_date_str[:10]

        # Location
        candidate_location = job_data.get('candidate_required_location', '')
        location = candidate_location if candidate_location else 'Remote - Worldwide'

        # Salary
        salary_text = job_data.get('salary', '')
        salary = salary_text if salary_text else 'Not Disclosed'

        # Description se skills extract karo
        description = job_data.get('description', '')
        skill_keywords = [
            'sql', 'python', 'power bi', 'tableau', 'excel', 'pandas',
            'numpy', 'etl', 'data visualization', 'analytics', 'agile',
            'jira', 'machine learning', 'statistical', 'reporting',
            'dashboard', 'data modeling', 'r programming', 'sas',
            'spark', 'hadoop', 'aws', 'azure', 'bi '
        ]
        desc_lower = description.lower()
        skills = [kw.strip() for kw in skill_keywords if kw in desc_lower]

        # Clean description (strip HTML tags, truncate)
        import re
        clean_desc = re.sub(r'<[^>]+>', '', description)
        if len(clean_desc) > 500:
            clean_desc = clean_desc[:500] + '...'

        # Apply link
        apply_link = job_data.get('url', '')

        # Company
        company = job_data.get('company_name', 'Unknown Company')

        # Job type
        job_type = job_data.get('job_type', '')

        return Job(
            title=title,
            company=company,
            location=f"Remote - {location}",
            salary=salary,
            experience=job_type if job_type else 'Not Specified',
            skills=skills,
            description=clean_desc,
            apply_link=apply_link,
            source='Remotive',
            posted_date=posted_date,
            is_expired=False,
        )

    except Exception as e:
        logger.error(f"Remotive job parse error: {e}")
        return None


def scrape() -> list[Job]:
    """
    Remotive API se remote jobs scrape karo
    (Scrape remote jobs from Remotive API)

    FREE API - no auth needed!
    """
    all_jobs: list[Job] = []
    seen_links: set[str] = set()

    logger.info("=" * 50)
    logger.info("Remotive scraping shuru (Starting Remotive scraping)...")
    logger.info("FREE API - Remote jobs worldwide")
    logger.info("=" * 50)

    # Unique categories collect karo (avoid duplicate API calls)
    search_terms = ['data analyst', 'business analyst', 'analyst', 'data', 'business intelligence']

    try:
        for term in search_terms:
            try:
                params = {
                    'search': term,
                    'limit': 30,
                }

                response = requests.get(
                    REMOTIVE_URL,
                    params=params,
                    timeout=20
                )
                response.raise_for_status()

                data = response.json()
                jobs_list = data.get('jobs', [])

                logger.info(f"Remotive: '{term}' → {len(jobs_list)} raw jobs found")

                for raw in jobs_list:
                    job = _parse_job(raw)
                    if job is None:
                        continue

                    # Title relevance check - broader keywords
                    title_lower = job.title.lower()
                    desc_lower = job.description.lower() if job.description else ''
                    
                    # Check title OR description for relevant keywords
                    relevant_title_kws = [
                        'analyst', 'analytics', 'data', 'business',
                        'bi ', 'intelligence', 'insight', 'reporting',
                        'dashboard', 'operations', 'strategy', 'transformation'
                    ]
                    relevant_in_title = any(kw in title_lower for kw in relevant_title_kws)
                    
                    # Also accept if description has many matching skills
                    relevant_in_desc = len(job.skills) >= 2  # At least 2 matching skills
                    
                    if not relevant_in_title and not relevant_in_desc:
                        continue

                    # Duplicate check
                    if job.apply_link and job.apply_link in seen_links:
                        continue

                    if job.apply_link:
                        seen_links.add(job.apply_link)
                    all_jobs.append(job)

                    if len(all_jobs) >= MAX_JOBS_PER_SOURCE:
                        logger.info(f"Remotive: Max limit ({MAX_JOBS_PER_SOURCE}) reached")
                        return all_jobs

            except requests.exceptions.HTTPError as e:
                logger.warning(f"Remotive HTTP error for '{term}': {e}")
            except requests.exceptions.ConnectionError:
                logger.warning("Remotive connection error")
            except Exception as e:
                logger.error(f"Remotive search error for '{term}': {e}")

    except Exception as e:
        logger.error(f"Remotive scraper fatal error: {e}")

    logger.info(f"Remotive: Total {len(all_jobs)} unique jobs found")
    return all_jobs


# ============================================================
# Direct run ke liye (For direct testing)
# ============================================================
if __name__ == '__main__':
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s | %(name)s | %(levelname)s | %(message)s'
    )
    jobs = scrape()
    print(f"\n{'='*70}")
    for i, j in enumerate(jobs[:10], 1):
        print(f"  {i}. {j.title} @ {j.company}")
        print(f"     Location: {j.location} | Salary: {j.salary}")
        print(f"     Link: {j.apply_link[:80]}")
        print()
    print(f"Total: {len(jobs)} jobs")
