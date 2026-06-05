"""
indeed_scraper.py - Indeed India Job Scraper (RSS Feed based)
Indeed ke RSS feeds se jobs fetch karta hai (Fetches jobs from Indeed RSS feeds)

RSS URL: https://in.indeed.com/rss?q={query}&l={location}&fromage=1
fromage=1 = last 24 hours mein post hui jobs (jobs posted in last 24 hours)

Note: Indeed RSS mein salary aur skills nahi milti, toh 'Not Disclosed' / [] set karenge
(Indeed RSS doesn't have salary/skills, so we set 'Not Disclosed' / [])
"""

import logging
import random
import time
from datetime import datetime, timedelta
from typing import Optional
from urllib.parse import quote_plus

import feedparser
import requests

# Project imports
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from models import Job
from config import TARGET_TITLES, LOCATIONS, FRESHNESS_DAYS, MAX_JOBS_PER_SOURCE

logger = logging.getLogger(__name__)

# ============================================================
# Constants
# ============================================================
RSS_BASE_URL: str = "https://in.indeed.com/rss"

HEADERS: dict[str, str] = {
    'User-Agent': (
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        'AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/120.0.0.0 Safari/537.36'
    ),
    'Accept': 'application/rss+xml, application/xml, text/xml',
    'Accept-Language': 'en-US,en;q=0.9,hi;q=0.8',
}


def _build_rss_url(query: str, location: str) -> str:
    """
    RSS feed ka URL banao (Build the RSS feed URL)
    
    Args:
        query: Search keyword (e.g., 'business analyst')
        location: City name (e.g., 'delhi')
    
    Returns:
        Complete RSS URL string
    """
    params: str = f"q={quote_plus(query)}&l={quote_plus(location)}&fromage={FRESHNESS_DAYS}"
    return f"{RSS_BASE_URL}?{params}"


def _is_fresh(entry: dict) -> bool:
    """
    Check karo ki job recent hai ya purani (Check if job is recent or old)
    
    Args:
        entry: feedparser entry dict
    
    Returns:
        True agar job FRESHNESS_DAYS ke andar post hui hai (if posted within FRESHNESS_DAYS)
    """
    try:
        # published_parsed ek time.struct_time hota hai (is a time.struct_time)
        published = entry.get('published_parsed')
        if published is None:
            # Agar date nahi mili, toh include kar lo benefit of doubt ke saath
            # (If no date found, include with benefit of doubt)
            return True

        pub_datetime = datetime(*published[:6])
        cutoff = datetime.now() - timedelta(days=FRESHNESS_DAYS + 1)  # +1 buffer
        return pub_datetime >= cutoff

    except Exception:
        return True  # Date parse nahi hui, include kar lo (Couldn't parse date, include it)


def _extract_company_from_description(description: str) -> str:
    """
    RSS description se company name nikalne ki koshish karo
    (Try to extract company name from RSS description)
    
    Indeed RSS mein description HTML hota hai jismein kabhi kabhi company milti hai
    (Indeed RSS description is HTML which sometimes contains company name)
    """
    try:
        # Common pattern: "Company Name - Location" ya description mein company hota hai
        # Simple extraction - agar aur detail chahiye toh BeautifulSoup use karo
        if ' - ' in description:
            # Pehla part company ho sakta hai (First part might be company)
            parts = description.split(' - ')
            if len(parts) >= 2:
                # HTML tags hatao (Remove HTML tags)
                import re
                company = re.sub(r'<[^>]+>', '', parts[0]).strip()
                if company and len(company) < 100:
                    return company
    except Exception:
        pass

    return 'Not Specified'


def _parse_entry(entry: dict) -> Optional[Job]:
    """
    Ek RSS feed entry ko Job dataclass mein convert karo
    (Convert an RSS feed entry to Job dataclass)
    
    Args:
        entry: feedparser feed entry
    
    Returns:
        Job object ya None agar invalid/old hai (Job object or None if invalid/old)
    """
    try:
        # Freshness check - purani job toh skip karo (Skip old jobs)
        if not _is_fresh(entry):
            logger.debug(f"Skipping old Indeed job: {entry.get('title', 'Unknown')}")
            return None

        title: str = entry.get('title', 'Unknown Title')

        # Company extract karo - source ya description se
        # (Extract company - from source or description)
        company: str = 'Not Specified'
        if hasattr(entry, 'source') and entry.source:
            company = entry.source.get('title', 'Not Specified') if isinstance(entry.source, dict) else str(entry.source)
        
        # Agar source se nahi mili toh description se try karo
        # (If not from source, try from description)
        if company == 'Not Specified':
            description: str = entry.get('description', '') or entry.get('summary', '')
            company = _extract_company_from_description(description)

        # Location - kabhi title mein hota hai "Role - Location" format mein
        # (Sometimes in title in "Role - Location" format)
        location: str = 'Not Specified'
        if ' - ' in title:
            parts = title.rsplit(' - ', 1)
            if len(parts) == 2:
                location = parts[1].strip()
                title = parts[0].strip()

        # Apply link
        apply_link: str = entry.get('link', '') or entry.get('id', '')

        # Posted date
        posted_date: str = ''
        if entry.get('published'):
            posted_date = entry['published']
        elif entry.get('published_parsed'):
            try:
                posted_date = datetime(*entry['published_parsed'][:6]).strftime('%d-%b-%Y')
            except Exception:
                posted_date = ''

        return Job(
            title=title,
            company=company,
            location=location,
            salary='Not Disclosed',  # RSS mein salary nahi hoti (No salary in RSS)
            experience='Not Specified',  # RSS mein experience nahi hota (No experience in RSS)
            skills=[],  # RSS mein skills nahi milti (No skills in RSS)
            description=entry.get('description', '') or entry.get('summary', ''),
            apply_link=apply_link,
            source='Indeed',
            posted_date=posted_date,
        )

    except Exception as e:
        logger.error(f"Indeed entry parse mein error (Error parsing Indeed entry): {e}")
        return None


def _fetch_feed(query: str, location: str) -> list[dict]:
    """
    Ek RSS feed fetch aur parse karo (Fetch and parse one RSS feed)
    
    Args:
        query: Search keyword
        location: Location string
    
    Returns:
        List of feedparser entries
    """
    url: str = _build_rss_url(query, location)

    try:
        # feedparser ko direct URL dene se pehle, requests se fetch karo
        # taaki headers set kar sakein (Fetch with requests first to set headers)
        response = requests.get(url, headers=HEADERS, timeout=15)
        response.raise_for_status()

        feed = feedparser.parse(response.content)

        if feed.bozo and feed.bozo_exception:
            logger.warning(
                f"Indeed RSS parse warning: {feed.bozo_exception} "
                f"(URL: {url})"
            )

        entries: list = feed.entries or []
        logger.info(
            f"Indeed: '{query}' + '{location}' → "
            f"{len(entries)} entries mili (found)"
        )
        return entries

    except requests.exceptions.HTTPError as e:
        logger.warning(f"Indeed HTTP error: {e}")
    except requests.exceptions.ConnectionError:
        logger.warning("Indeed connection error - internet check karo (check internet)")
    except requests.exceptions.Timeout:
        logger.warning("Indeed request timeout ho gaya (request timed out)")
    except Exception as e:
        logger.error(f"Indeed feed fetch mein unexpected error: {e}")

    return []


def scrape() -> list[Job]:
    """
    Indeed India se saari relevant jobs scrape karo via RSS
    (Scrape all relevant jobs from Indeed India via RSS)
    
    - Har TARGET_TITLE aur LOCATION combination ke liye RSS feed parse karta hai
    - fromage=1 se sirf 24 hour jobs aati hain
    - Duplicates remove karta hai apply_link ke basis pe
    
    Returns:
        list[Job]: Unique scraped jobs
    """
    all_jobs: list[Job] = []
    seen_links: set[str] = set()  # Duplicate detection ke liye (For duplicate detection)

    logger.info("=" * 50)
    logger.info("Indeed scraping shuru (Starting Indeed scraping)...")
    logger.info("=" * 50)

    try:
        for title in TARGET_TITLES:
            for loc_key, loc_config in LOCATIONS.items():
                # Location string banao (Build location string)
                search_location: str = loc_config['aliases'][0]

                # Remote ke liye empty location (Empty location for remote)
                if loc_key == 'remote':
                    search_location = 'remote'

                # Polite delay - server par load mat dalo (Don't overload the server)
                time.sleep(random.uniform(1.0, 2.0))

                entries: list = _fetch_feed(title, search_location)

                for entry in entries:
                    job: Optional[Job] = _parse_entry(entry)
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
                            f"Indeed: Max limit ({MAX_JOBS_PER_SOURCE}) reach ho gayi "
                            f"(Max limit reached)"
                        )
                        return all_jobs

    except Exception as e:
        logger.error(f"Indeed scraper mein fatal error: {e}")

    logger.info(f"Indeed: Total {len(all_jobs)} unique jobs mili (found)")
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
