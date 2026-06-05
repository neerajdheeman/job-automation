"""
timesjobs_scraper.py - TimesJobs.com Job Scraper
TimesJobs ki website se HTML parse karke jobs nikalta hai
(Parses HTML from TimesJobs website to extract jobs)

URL Pattern:
https://www.timesjobs.com/candidate/job-search.html?searchType=personal498&from=submit
  &txtKeywords={query}&txtLocation={location}
  &cboWorkExp1={min_exp}&cboWorkExp2={max_exp}&postWeek=0

postWeek=0 = recent posts
"""

import logging
import random
import re
import time
from typing import Optional
from urllib.parse import quote_plus

import requests
from bs4 import BeautifulSoup, Tag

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
BASE_URL: str = "https://www.timesjobs.com/candidate/job-search.html"

HEADERS: dict[str, str] = {
    'User-Agent': (
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        'AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/120.0.0.0 Safari/537.36'
    ),
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.9,hi;q=0.8',
    'Accept-Encoding': 'gzip, deflate, br',
    'Connection': 'keep-alive',
}

# Ye dates wali jobs rakhni hain, baaki skip (Keep jobs with these dates, skip rest)
FRESH_DATE_MARKERS: set[str] = {
    'today',
    'yesterday',
    '1 day ago',
    '2 days ago',
    'just now',
    'few hours ago',
    'a few hours ago',
}

# Ye dates wali jobs purani hain, skip karo (Jobs with these dates are old, skip)
OLD_DATE_MARKERS: set[str] = {
    'few months ago',
    'a few months ago',
    'months ago',
    'few weeks ago',
    'a few weeks ago',
    'weeks ago',
    '30+ days ago',
}


def _build_url(keyword: str, location: str) -> str:
    """
    Search URL banao (Build the search URL)
    
    Args:
        keyword: Job title / role
        location: City name
    
    Returns:
        Complete search URL
    """
    # Experience range: current_exp - 1 to current_exp + 2
    min_exp: int = max(0, EXPERIENCE_YEARS - 1)
    max_exp: int = EXPERIENCE_YEARS + 2

    params: str = (
        f"searchType=personalizedSearch&from=submit"
        f"&txtKeywords={quote_plus(keyword)}"
        f"&txtLocation={quote_plus(location)}"
        f"&cboWorkExp1={min_exp}"
        f"&cboWorkExp2={max_exp}"
        f"&postWeek=0"
    )
    return f"{BASE_URL}?{params}"


def _is_fresh_posting(posted_text: str) -> bool:
    """
    Check karo ki job ki date fresh hai ya purani
    (Check if the job posting date is fresh or old)
    
    Args:
        posted_text: Raw text like 'Posted few days ago', 'Posted today'
    
    Returns:
        True agar fresh hai (if fresh)
    """
    text_lower: str = posted_text.lower().strip()

    # Purani dates ko turant reject karo (Immediately reject old dates)
    for old_marker in OLD_DATE_MARKERS:
        if old_marker in text_lower:
            return False

    # Fresh markers check karo (Check fresh markers)
    for fresh_marker in FRESH_DATE_MARKERS:
        if fresh_marker in text_lower:
            return True

    # "X days ago" pattern check karo (Check "X days ago" pattern)
    days_match = re.search(r'(\d+)\s*days?\s*ago', text_lower)
    if days_match:
        days: int = int(days_match.group(1))
        return days <= 2  # 2 din tak ki jobs rakhni hain (Keep jobs up to 2 days old)

    # Agar koi pattern match nahi hua, include kar lo
    # (If no pattern matched, include it)
    return True


def _parse_job_card(card: Tag) -> Optional[Job]:
    """
    Ek HTML job card ko Job dataclass mein convert karo
    (Convert an HTML job card to Job dataclass)
    
    Args:
        card: BeautifulSoup Tag object (div.clearfix.job-bx.wht-shd-bx)
    
    Returns:
        Job object ya None agar invalid/old hai
    """
    try:
        # ---- Title & Apply Link ----
        title_tag = card.find('h2')
        title: str = 'Unknown Title'
        apply_link: str = ''

        if title_tag:
            a_tag = title_tag.find('a')
            if a_tag:
                title = a_tag.get_text(strip=True)
                apply_link = a_tag.get('href', '')

        # ---- Company Name ----
        company: str = 'Not Specified'
        company_tag = card.find('h3', class_='joblist-comp-name')
        if company_tag:
            company = company_tag.get_text(strip=True)

        # ---- Location ----
        # TimesJobs mein location usually header area ya ul.top-jd-dtl mein hota hai
        # (Location is usually in header area or ul.top-jd-dtl)
        location: str = 'Not Specified'
        
        # Try multiple selectors for location
        loc_candidates = [
            card.find('ul', class_='top-jd-dtl'),
            card.find('span', class_='srp-loc'),
        ]
        
        for loc_elem in loc_candidates:
            if loc_elem:
                # Location li elements mein hota hai (Location is in li elements)
                loc_items = loc_elem.find_all('li') if loc_elem.name == 'ul' else [loc_elem]
                for li in loc_items:
                    li_text = li.get_text(strip=True)
                    # Location wale li mein usually city name hota hai
                    # Icon/label hatao (Remove icon/label)
                    if li_text and 'location' not in li_text.lower():
                        # Multiple header items mein se location dhundho
                        pass
                loc_text = loc_elem.get_text(strip=True)
                if loc_text:
                    location = loc_text
                    break

        # ---- Experience ----
        experience: str = 'Not Specified'
        # Experience bhi top-jd-dtl mein ya alag span mein hota hai
        exp_elem = card.find('span', class_='srp-exp')
        if exp_elem:
            experience = exp_elem.get_text(strip=True)

        # ---- Skills ----
        skills: list[str] = []
        skills_tag = card.find('span', class_='srp-skills')
        if skills_tag:
            raw_skills: str = skills_tag.get_text(strip=True)
            skills = [s.strip() for s in raw_skills.split(',') if s.strip()]

        # ---- Posted Date ----
        posted_date: str = ''
        posted_tag = card.find('span', class_='sim-posted')
        if posted_tag:
            posted_date = posted_tag.get_text(strip=True)

        # ---- Freshness check - purani job skip karo ----
        # (Skip old jobs)
        if posted_date and not _is_fresh_posting(posted_date):
            logger.debug(f"Skipping old TimesJobs posting: '{title}' ({posted_date})")
            return None

        # ---- Salary ----
        salary: str = 'Not Disclosed'
        salary_tag = card.find('span', class_='srp-salary')
        if salary_tag:
            salary = salary_tag.get_text(strip=True) or 'Not Disclosed'

        return Job(
            title=title,
            company=company,
            location=location,
            salary=salary,
            experience=experience,
            skills=skills,
            description='',  # Card mein full description nahi hota (No full description in card)
            apply_link=apply_link,
            source='TimesJobs',
            posted_date=posted_date,
        )

    except Exception as e:
        logger.error(f"TimesJobs card parse mein error (Error parsing card): {e}")
        return None


def _fetch_page(keyword: str, location: str) -> list[Tag]:
    """
    Ek search page fetch karo aur job cards nikalo
    (Fetch a search page and extract job cards)
    
    Args:
        keyword: Search keyword
        location: Location string
    
    Returns:
        List of BeautifulSoup Tag objects (job cards)
    """
    url: str = _build_url(keyword, location)

    try:
        response = requests.get(url, headers=HEADERS, timeout=15)
        response.raise_for_status()

        soup = BeautifulSoup(response.text, 'html.parser')

        # Job cards find karo (Find job cards)
        cards: list[Tag] = soup.find_all('li', class_='clearfix job-bx wht-shd-bx')

        # Agar li se nahi mile toh div try karo (If not found with li, try div)
        if not cards:
            cards = soup.find_all('div', class_='clearfix job-bx wht-shd-bx')

        logger.info(
            f"TimesJobs: '{keyword}' + '{location}' → "
            f"{len(cards)} job cards mili (found)"
        )
        return cards

    except requests.exceptions.HTTPError as e:
        logger.warning(f"TimesJobs HTTP error: {e}")
    except requests.exceptions.ConnectionError:
        logger.warning("TimesJobs connection error - internet check karo (check internet)")
    except requests.exceptions.Timeout:
        logger.warning("TimesJobs request timeout ho gaya (request timed out)")
    except Exception as e:
        logger.error(f"TimesJobs fetch mein unexpected error: {e}")

    return []


def scrape() -> list[Job]:
    """
    TimesJobs.com se saari relevant jobs scrape karo
    (Scrape all relevant jobs from TimesJobs.com)
    
    - Har TARGET_TITLE aur LOCATION combination ke liye page parse karta hai
    - Sirf fresh jobs rakhta hai (today, yesterday, 1-2 days ago)
    - Duplicates remove karta hai apply_link ke basis pe
    
    Returns:
        list[Job]: Unique scraped jobs
    """
    all_jobs: list[Job] = []
    seen_links: set[str] = set()  # Duplicate detection ke liye (For duplicate detection)

    logger.info("=" * 50)
    logger.info("TimesJobs scraping shuru (Starting TimesJobs scraping)...")
    logger.info("=" * 50)

    try:
        for title in TARGET_TITLES:
            for loc_key, loc_config in LOCATIONS.items():
                # Location string banao (Build location string)
                search_location: str = loc_config['aliases'][0]

                # Polite delay
                time.sleep(random.uniform(1.5, 3.0))

                cards: list[Tag] = _fetch_page(title, search_location)

                for card in cards:
                    job: Optional[Job] = _parse_job_card(card)
                    if job is None:
                        continue

                    # Duplicate check
                    if job.apply_link and job.apply_link in seen_links:
                        continue

                    if job.apply_link:
                        seen_links.add(job.apply_link)
                    all_jobs.append(job)

                    # Max limit check
                    if len(all_jobs) >= MAX_JOBS_PER_SOURCE:
                        logger.info(
                            f"TimesJobs: Max limit ({MAX_JOBS_PER_SOURCE}) reach ho gayi "
                            f"(Max limit reached)"
                        )
                        return all_jobs

    except Exception as e:
        logger.error(f"TimesJobs scraper mein fatal error: {e}")

    logger.info(f"TimesJobs: Total {len(all_jobs)} unique jobs mili (found)")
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
