"""
naukri_scraper.py - Naukri.com Job Scraper
Naukri search page se jobs fetch karta hai using session + HTML parsing
(Fetches jobs from Naukri search pages using session cookies)

Strategy: 
1. Pehle homepage visit karke cookies le lo (Visit homepage first for cookies)
2. Phir search page fetch karo (Then fetch search results page)
3. Page mein embedded JSON data se jobs parse karo (Parse jobs from embedded JSON)
"""

import json
import logging
import random
import re
import time
from typing import Optional
from urllib.parse import quote_plus

import requests
from bs4 import BeautifulSoup

# Project imports
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from models import Job
from config import TARGET_TITLES, LOCATIONS, EXPERIENCE_YEARS, MAX_JOBS_PER_SOURCE

logger = logging.getLogger(__name__)

# ============================================================
# Constants
# ============================================================

# Browser jaisa dikhna chahiye (Must look like a real browser)
BROWSER_HEADERS: dict[str, str] = {
    'User-Agent': (
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        'AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/125.0.0.0 Safari/537.36'
    ),
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.9,hi;q=0.8',
    'Accept-Encoding': 'gzip, deflate, br',
    'Connection': 'keep-alive',
    'Upgrade-Insecure-Requests': '1',
    'Cache-Control': 'max-age=0',
}

# Naukri API headers (session ke baad use hoge)
API_HEADERS: dict[str, str] = {
    'User-Agent': (
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        'AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/125.0.0.0 Safari/537.36'
    ),
    'Accept': 'application/json',
    'Accept-Language': 'en-US,en;q=0.9,hi;q=0.8',
    'Accept-Encoding': 'gzip, deflate, br',
    'Referer': 'https://www.naukri.com/',
    'appid': '109',
    'systemid': 'Naukri',
    'Connection': 'keep-alive',
}


def _build_search_url(keyword: str, location: str) -> str:
    """
    Naukri search URL banao (Build Naukri search URL)
    Format: https://www.naukri.com/{keyword}-jobs-in-{location}?experience={exp}
    
    Args:
        keyword: Job role (e.g., 'business analyst')
        location: City name (e.g., 'delhi ncr')
    
    Returns:
        Complete search URL string
    """
    # Keyword ko URL-friendly banao (Make keyword URL-friendly)
    kw_slug = keyword.strip().lower().replace(' ', '-')
    
    if location and location.strip():
        loc_slug = location.strip().lower().replace(' ', '-')
        url = f"https://www.naukri.com/{kw_slug}-jobs-in-{loc_slug}"
    else:
        # Remote / no specific location
        url = f"https://www.naukri.com/{kw_slug}-jobs"
    
    url += f"?experience={EXPERIENCE_YEARS}"
    return url


def _is_expired(job_data: dict) -> bool:
    """
    Check karo ki job expired hai ya nahi (Check if the job is expired)
    """
    try:
        footer = str(job_data.get('footerPlaceholderLabel', '') or '')
        if 'expired' in footer.lower():
            return True
        
        ambition_data = job_data.get('ambitionBoxData', {}) or {}
        if isinstance(ambition_data, dict) and ambition_data.get('Status', '').lower() == 'closed':
            return True
        
    except (AttributeError, TypeError):
        pass
    
    return False


def _parse_job(job_data: dict) -> Optional[Job]:
    """
    Ek raw job object ko Job dataclass mein convert karo
    (Convert a raw job object to our Job dataclass)
    """
    try:
        if _is_expired(job_data):
            logger.debug(f"Skipping expired job: {job_data.get('title', 'Unknown')}")
            return None
        
        # Placeholders se details nikalo
        placeholders = job_data.get('placeholders', [])
        placeholder_map: dict[str, str] = {}
        if isinstance(placeholders, list):
            for ph in placeholders:
                if isinstance(ph, dict):
                    placeholder_map[ph.get('type', '')] = ph.get('label', '')
        
        # Skills extract karo
        raw_skills = str(job_data.get('tagsAndSkills', '') or '')
        skills = [s.strip() for s in raw_skills.split(',') if s.strip()]
        
        # Apply link banao
        jd_url = job_data.get('jdURL', '') or ''
        apply_link = f"https://www.naukri.com{jd_url}" if jd_url else ''
        
        # Posted date
        posted_date = (
            job_data.get('footerPlaceholderLabel', '') or
            job_data.get('createdDate', '') or
            ''
        )
        
        return Job(
            title=job_data.get('title', 'Unknown Title'),
            company=job_data.get('companyName', 'Unknown Company'),
            location=placeholder_map.get('location', 'Not Specified'),
            salary=placeholder_map.get('salary', 'Not Disclosed'),
            experience=placeholder_map.get('experience', 'Not Specified'),
            skills=skills,
            description=job_data.get('jobDescription', ''),
            apply_link=apply_link,
            source='Naukri',
            posted_date=posted_date,
        )
    except Exception as e:
        logger.error(f"Naukri job parse error: {e}")
        return None


def _parse_job_from_html(card) -> Optional[Job]:
    """
    HTML job card se Job object banao (Create Job from HTML card)
    Fallback method jab JSON embedded data na mile
    """
    try:
        # Title
        title_elem = card.select_one('a.title')
        title = title_elem.get_text(strip=True) if title_elem else ''
        apply_link = title_elem.get('href', '') if title_elem else ''
        
        if not title:
            return None
        
        # Company
        company_elem = card.select_one('a.comp-name, .comp-name, .subTitle')
        company = company_elem.get_text(strip=True) if company_elem else 'Unknown'
        
        # Experience
        exp_elem = card.select_one('.expwdth, .experience, .exp')
        experience = exp_elem.get_text(strip=True) if exp_elem else 'Not Specified'
        
        # Salary
        salary_elem = card.select_one('.salary, .sal')
        salary = salary_elem.get_text(strip=True) if salary_elem else 'Not Disclosed'
        
        # Location
        loc_elem = card.select_one('.location, .loc, .locWdth')
        location = loc_elem.get_text(strip=True) if loc_elem else 'Not Specified'
        
        # Skills
        skills_elem = card.select('.tag-li, .dot-gt li, .skill')
        skills = [s.get_text(strip=True) for s in skills_elem if s.get_text(strip=True)]
        
        # Description
        desc_elem = card.select_one('.job-desc, .desc')
        description = desc_elem.get_text(strip=True) if desc_elem else ''
        
        return Job(
            title=title,
            company=company,
            location=location,
            salary=salary,
            experience=experience,
            skills=skills,
            description=description,
            apply_link=apply_link,
            source='Naukri',
            posted_date='',
        )
    except Exception as e:
        logger.error(f"Naukri HTML parse error: {e}")
        return None


def _fetch_with_session(url: str, session: requests.Session) -> tuple[list[dict], str]:
    """
    Session ke saath page fetch karo aur jobs extract karo
    (Fetch page with session and extract jobs)
    
    Returns:
        tuple: (list of job dicts from JSON, raw HTML text)
    """
    try:
        response = session.get(url, headers=BROWSER_HEADERS, timeout=20)
        response.raise_for_status()
        
        html_text = response.text
        jobs_data = []
        
        # Method 1: Page mein embedded JSON data dhundho (Find embedded JSON in page)
        # Naukri often has __NEXT_DATA__ or initialData in script tags
        soup = BeautifulSoup(html_text, 'lxml')
        
        # Try __NEXT_DATA__ (Next.js pattern)
        next_data_script = soup.find('script', id='__NEXT_DATA__')
        if next_data_script:
            try:
                next_data = json.loads(next_data_script.string)
                # Navigate to job listings in the data structure
                props = next_data.get('props', {}).get('pageProps', {})
                initial_data = props.get('initialData', {}) or props
                job_details = initial_data.get('jobDetails', [])
                if job_details:
                    jobs_data = job_details
                    logger.debug(f"Found {len(jobs_data)} jobs in __NEXT_DATA__")
            except (json.JSONDecodeError, AttributeError) as e:
                logger.debug(f"__NEXT_DATA__ parse failed: {e}")
        
        # Method 2: Try finding jobDetails in any script tag
        if not jobs_data:
            for script in soup.find_all('script'):
                if script.string and 'jobDetails' in (script.string or ''):
                    # Try to extract the JSON object
                    match = re.search(r'"jobDetails"\s*:\s*(\[.*?\])\s*[,}]', script.string, re.DOTALL)
                    if match:
                        try:
                            jobs_data = json.loads(match.group(1))
                            logger.debug(f"Found {len(jobs_data)} jobs in script tag")
                            break
                        except json.JSONDecodeError:
                            pass
        
        return jobs_data, html_text
    
    except requests.exceptions.HTTPError as e:
        logger.warning(f"Naukri HTTP error: {e}")
    except requests.exceptions.ConnectionError:
        logger.warning("Naukri connection error - internet check karo")
    except requests.exceptions.Timeout:
        logger.warning("Naukri request timeout")
    except Exception as e:
        logger.error(f"Naukri fetch error: {e}")
    
    return [], ''


def scrape() -> list[Job]:
    """
    Naukri.com se saari relevant jobs scrape karo
    (Scrape all relevant jobs from Naukri.com)
    
    Strategy:
    1. Session banao aur homepage visit karo cookies ke liye
    2. Har role + location ke liye search page fetch karo
    3. Embedded JSON se ya HTML se jobs extract karo
    """
    all_jobs: list[Job] = []
    seen_links: set[str] = set()
    
    logger.info("=" * 50)
    logger.info("Naukri scraping shuru (Starting Naukri scraping)...")
    logger.info("=" * 50)
    
    try:
        # Step 1: Session banao aur cookies lo (Create session and get cookies)
        session = requests.Session()
        logger.info("Naukri homepage visit karke cookies le rahe hain...")
        
        try:
            session.get(
                'https://www.naukri.com/',
                headers=BROWSER_HEADERS,
                timeout=15
            )
            time.sleep(random.uniform(1.0, 2.0))
        except Exception as e:
            logger.warning(f"Homepage visit failed: {e}. Continuing without cookies...")
        
        # Step 2: Also try the API approach with session cookies
        # Sometimes the API works when you have proper session cookies
        api_works = False
        try:
            test_resp = session.get(
                'https://www.naukri.com/jobapi/v3/search',
                params={
                    'noOfResults': '5',
                    'urlType': 'search_by_key_loc',
                    'searchType': 'adv',
                    'keyword': 'data analyst',
                    'experience': str(EXPERIENCE_YEARS),
                    'pageNo': '1',
                },
                headers=API_HEADERS,
                timeout=15
            )
            if test_resp.status_code == 200:
                test_data = test_resp.json()
                if test_data.get('jobDetails'):
                    api_works = True
                    logger.info("Naukri API working with session cookies! ✅")
        except Exception:
            pass
        
        if not api_works:
            logger.info("Naukri API blocked, using HTML scraping approach...")
        
        # Step 3: Har role + location ke liye search karo
        for title in TARGET_TITLES[:3]:  # Top 3 roles only to save time
            for loc_key, loc_config in LOCATIONS.items():
                search_location = loc_config['aliases'][0]
                if loc_key == 'remote':
                    search_location = ''
                
                # Rate limiting
                time.sleep(random.uniform(1.5, 3.0))
                
                if api_works:
                    # API approach
                    try:
                        params = {
                            'noOfResults': '20',
                            'urlType': 'search_by_key_loc',
                            'searchType': 'adv',
                            'keyword': title,
                            'location': search_location,
                            'experience': str(EXPERIENCE_YEARS),
                            'pageNo': '1',
                        }
                        resp = session.get(
                            'https://www.naukri.com/jobapi/v3/search',
                            params=params,
                            headers=API_HEADERS,
                            timeout=15
                        )
                        if resp.status_code == 200:
                            data = resp.json()
                            raw_jobs = data.get('jobDetails', [])
                            for raw in raw_jobs:
                                job = _parse_job(raw)
                                if job and job.apply_link not in seen_links:
                                    seen_links.add(job.apply_link)
                                    all_jobs.append(job)
                            logger.info(
                                f"Naukri API: '{title}' + '{search_location or 'remote'}' → "
                                f"{len(raw_jobs)} jobs"
                            )
                    except Exception as e:
                        logger.warning(f"Naukri API call failed: {e}")
                else:
                    # HTML scraping approach
                    url = _build_search_url(title, search_location)
                    logger.info(f"Fetching: {url}")
                    
                    jobs_data, html_text = _fetch_with_session(url, session)
                    
                    if jobs_data:
                        # JSON data mila - parse karo
                        for raw in jobs_data:
                            job = _parse_job(raw)
                            if job and job.apply_link and job.apply_link not in seen_links:
                                seen_links.add(job.apply_link)
                                all_jobs.append(job)
                        logger.info(f"  → {len(jobs_data)} jobs from JSON data")
                    elif html_text:
                        # Fallback: HTML cards parse karo
                        soup = BeautifulSoup(html_text, 'lxml')
                        cards = soup.select('.srp-jobtuple-wrapper, .jobTuple, article.jobTuple')
                        for card in cards:
                            job = _parse_job_from_html(card)
                            if job and job.apply_link and job.apply_link not in seen_links:
                                seen_links.add(job.apply_link)
                                all_jobs.append(job)
                        logger.info(f"  → {len(cards)} jobs from HTML cards")
                    else:
                        logger.warning(f"  → No jobs found for '{title}' + '{search_location or 'remote'}'")
                
                # Max limit check
                if len(all_jobs) >= MAX_JOBS_PER_SOURCE:
                    logger.info(f"Naukri: Max limit ({MAX_JOBS_PER_SOURCE}) reached")
                    return all_jobs
    
    except Exception as e:
        logger.error(f"Naukri scraper fatal error: {e}")
    
    logger.info(f"Naukri: Total {len(all_jobs)} unique jobs found")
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
    for j in jobs[:5]:
        print(f"  → {j.title} @ {j.company} | {j.location} | {j.source}")
    print(f"\nTotal: {len(jobs)} jobs")
