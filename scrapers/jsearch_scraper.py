"""
jsearch_scraper.py - JSearch API Scraper (via RapidAPI)
LinkedIn, Indeed, Glassdoor, ZipRecruiter sab platforms se jobs laata hai
(Fetches jobs from LinkedIn, Indeed, Glassdoor, ZipRecruiter via JSearch API)

API: https://rapidapi.com/letscrape-6bRBa3QguO5/api/jsearch
Free Tier: 200 requests/month (daily automation ke liye kaafi hai)

Setup:
1. RapidAPI pe free account banao: https://rapidapi.com/
2. JSearch API subscribe karo (free): https://rapidapi.com/letscrape-6bRBa3QguO5/api/jsearch
3. API key copy karo
4. Environment variable set karo: RAPIDAPI_KEY=your_key
"""

import logging
import os
import time
import random
from typing import Optional
from datetime import datetime, timedelta

import requests

# Project imports
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from models import Job
from config import TARGET_TITLES, LOCATIONS, EXPERIENCE_YEARS, MAX_JOBS_PER_SOURCE

logger = logging.getLogger(__name__)

# ============================================================
# Constants
# ============================================================
JSEARCH_URL = "https://jsearch.p.rapidapi.com/search"

def _get_api_key() -> str:
    """RapidAPI key environment variable se lo (Get RapidAPI key from env)"""
    key = os.environ.get('RAPIDAPI_KEY', '')
    if not key:
        logger.warning(
            "RAPIDAPI_KEY environment variable set nahi hai! "
            "JSearch scraper skip ho jayega. "
            "Free API key yahan se lo: https://rapidapi.com/letscrape-6bRBa3QguO5/api/jsearch"
        )
    return key


def _build_query(role: str, location: str) -> str:
    """
    JSearch ke liye search query banao (Build search query for JSearch)
    
    Args:
        role: Job title (e.g., 'data analyst')
        location: City or 'remote'
    
    Returns:
        Query string for JSearch API
    """
    if location.lower() in ['remote', 'work from home', 'wfh', 'anywhere']:
        return f"{role} remote in India"
    else:
        return f"{role} in {location}, India"


def _parse_job(job_data: dict) -> Optional[Job]:
    """
    JSearch API response se Job object banao (Create Job from JSearch API response)
    
    Args:
        job_data: Single job dict from API response
    
    Returns:
        Job object or None if invalid/expired
    """
    try:
        # Check if job is expired
        is_expired = job_data.get('job_is_expired', False)
        if is_expired:
            logger.debug(f"Skipping expired job: {job_data.get('job_title', 'Unknown')}")
            return None
        
        # Check posting date - only include fresh jobs (last 7 days)
        posted_at = job_data.get('job_posted_at_datetime_utc', '')
        if posted_at:
            try:
                posted_date = datetime.fromisoformat(posted_at.replace('Z', '+00:00'))
                if posted_date < datetime.now(posted_date.tzinfo) - timedelta(days=7):
                    return None
            except (ValueError, TypeError):
                pass
        
        # Extract salary
        min_salary = job_data.get('job_min_salary')
        max_salary = job_data.get('job_max_salary')
        salary_currency = job_data.get('job_salary_currency', '')
        salary_period = job_data.get('job_salary_period', '')
        
        if min_salary and max_salary:
            salary = f"{salary_currency} {min_salary:,.0f} - {max_salary:,.0f} {salary_period}"
        elif min_salary:
            salary = f"{salary_currency} {min_salary:,.0f}+ {salary_period}"
        else:
            salary = 'Not Disclosed'
        
        # Extract required skills from highlights
        skills = []
        highlights = job_data.get('job_highlights', {})
        if isinstance(highlights, dict):
            qualifications = highlights.get('Qualifications', [])
            if isinstance(qualifications, list):
                # Extract skill keywords from qualification lines
                skill_keywords = [
                    'sql', 'python', 'power bi', 'tableau', 'excel', 'pandas',
                    'numpy', 'etl', 'data visualization', 'analytics', 'r ',
                    'sas', 'spark', 'hadoop', 'aws', 'azure', 'agile',
                    'jira', 'machine learning', 'statistical', 'bi ',
                    'reporting', 'dashboard', 'data modeling'
                ]
                qual_text = ' '.join(qualifications).lower()
                skills = [kw.strip() for kw in skill_keywords if kw in qual_text]
        
        # Experience requirement
        experience_required = job_data.get('job_required_experience', {})
        if isinstance(experience_required, dict):
            min_exp = experience_required.get('required_experience_in_months')
            if min_exp:
                years = min_exp / 12
                experience = f"{years:.0f}+ years"
            else:
                exp_text = experience_required.get('experience_mentioned', False)
                experience = 'Experience Required' if exp_text else 'Not Specified'
        else:
            experience = 'Not Specified'
        
        # Location
        city = job_data.get('job_city', '')
        state = job_data.get('job_state', '')
        country = job_data.get('job_country', '')
        is_remote = job_data.get('job_is_remote', False)
        
        if is_remote:
            location = f"Remote{f' - {city}' if city else ''}"
        elif city and state:
            location = f"{city}, {state}"
        elif city:
            location = city
        else:
            location = country or 'Not Specified'
        
        # Source platform
        publisher = job_data.get('job_publisher', 'Unknown')
        
        # Apply link
        apply_link = job_data.get('job_apply_link', '')
        if not apply_link:
            apply_link = job_data.get('job_google_link', '')
        
        # Posted date formatting
        posted_date_str = ''
        if posted_at:
            try:
                dt = datetime.fromisoformat(posted_at.replace('Z', '+00:00'))
                posted_date_str = dt.strftime('%d-%b-%Y')
            except (ValueError, TypeError):
                posted_date_str = posted_at
        
        # Description (truncated for storage)
        description = job_data.get('job_description', '')
        if len(description) > 500:
            description = description[:500] + '...'
        
        return Job(
            title=job_data.get('job_title', 'Unknown Title'),
            company=job_data.get('employer_name', 'Unknown Company'),
            location=location,
            salary=salary,
            experience=experience,
            skills=skills,
            description=description,
            apply_link=apply_link,
            source=f"JSearch ({publisher})",
            posted_date=posted_date_str,
            is_expired=False,
        )
    
    except Exception as e:
        logger.error(f"JSearch job parse error: {e}")
        return None


def _search_jobs(query: str, api_key: str, page: int = 1, num_pages: int = 1) -> list[dict]:
    """
    JSearch API se jobs search karo (Search jobs via JSearch API)
    
    Args:
        query: Search query string
        api_key: RapidAPI key
        page: Page number (1-indexed)
        num_pages: Number of pages to fetch
    
    Returns:
        List of raw job dicts from API
    """
    headers = {
        'X-RapidAPI-Key': api_key,
        'X-RapidAPI-Host': 'jsearch.p.rapidapi.com'
    }
    
    params = {
        'query': query,
        'page': str(page),
        'num_pages': str(num_pages),
        'date_posted': 'week',  # Sirf last week ki jobs (Only last week's jobs)
        'country': 'in',  # India
    }
    
    try:
        response = requests.get(
            JSEARCH_URL,
            headers=headers,
            params=params,
            timeout=20
        )
        response.raise_for_status()
        
        data = response.json()
        jobs = data.get('data', [])
        
        logger.info(f"JSearch: '{query}' → {len(jobs)} jobs found")
        return jobs
    
    except requests.exceptions.HTTPError as e:
        if '429' in str(e):
            logger.warning("JSearch rate limit hit! Thoda wait karo (rate limited, waiting)...")
            time.sleep(5)
        elif '403' in str(e):
            logger.error(
                "JSearch API key invalid ya expired hai! "
                "Naya key lo: https://rapidapi.com/letscrape-6bRBa3QguO5/api/jsearch"
            )
        else:
            logger.warning(f"JSearch HTTP error: {e}")
    except requests.exceptions.ConnectionError:
        logger.warning("JSearch connection error - internet check karo")
    except requests.exceptions.Timeout:
        logger.warning("JSearch request timeout")
    except Exception as e:
        logger.error(f"JSearch fetch error: {e}")
    
    return []


def scrape() -> list[Job]:
    """
    JSearch API se jobs scrape karo - LinkedIn, Indeed, Glassdoor sab cover hota hai
    (Scrape jobs via JSearch API - covers LinkedIn, Indeed, Glassdoor)
    
    Free tier: 200 requests/month
    Daily usage: ~5-10 requests (well within limit)
    """
    all_jobs: list[Job] = []
    seen_links: set[str] = set()
    
    logger.info("=" * 50)
    logger.info("JSearch scraping shuru (Starting JSearch scraping)...")
    logger.info("Covers: LinkedIn, Indeed, Glassdoor, ZipRecruiter")
    logger.info("=" * 50)
    
    # API key check
    api_key = _get_api_key()
    if not api_key:
        logger.warning("JSearch skipped - API key nahi hai")
        return []
    
    try:
        # Strategy: Search each role with each location
        # Budget: ~9 queries (3 roles × 3 locations) = 9 requests/day
        # Monthly: 9 × 30 = 270, but free tier is 200, so limit to 2 roles × 3 locations = 6
        search_roles = TARGET_TITLES[:2]  # Top 2 roles: business analyst, data analyst
        
        for role in search_roles:
            for loc_key, loc_config in LOCATIONS.items():
                location = loc_config['aliases'][0]
                
                # Rate limiting - API ke liye polite rehna hai
                time.sleep(random.uniform(1.0, 2.0))
                
                query = _build_query(role, location)
                raw_jobs = _search_jobs(query, api_key)
                
                for raw in raw_jobs:
                    job = _parse_job(raw)
                    if job is None:
                        continue
                    
                    # Duplicate check
                    if job.apply_link and job.apply_link in seen_links:
                        continue
                    
                    if job.apply_link:
                        seen_links.add(job.apply_link)
                    all_jobs.append(job)
                    
                    # Max limit
                    if len(all_jobs) >= MAX_JOBS_PER_SOURCE:
                        logger.info(f"JSearch: Max limit ({MAX_JOBS_PER_SOURCE}) reached")
                        return all_jobs
    
    except Exception as e:
        logger.error(f"JSearch scraper fatal error: {e}")
    
    logger.info(f"JSearch: Total {len(all_jobs)} unique jobs found")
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
        print(f"     📍 {j.location} | 💰 {j.salary} | 🏢 {j.source}")
        print(f"     🔗 {j.apply_link[:80]}...")
        print()
    print(f"Total: {len(jobs)} jobs")
