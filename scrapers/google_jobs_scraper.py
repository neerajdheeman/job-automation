"""
google_jobs_scraper.py - Google Search Based Job Scraper
Google search se jobs aggregate karta hai - Naukri, LinkedIn, Indeed sab platforms cover hote hain
(Aggregates jobs from Google search - covers Naukri, LinkedIn, Indeed, and more)

Strategy:
1. Google mein "data analyst jobs in delhi ncr site:naukri.com" type queries search karo
2. Results se job links aur details extract karo
3. Har job page visit karke details parse karo (optional - for speed we parse from search results)

Ye sabse reliable approach hai kyunki:
- Google rarely blocks (if we're polite with rate limits)
- Covers multiple job platforms in one go
- Gets freshest results
"""

import logging
import random
import re
import time
from typing import Optional
from urllib.parse import urlparse, parse_qs, unquote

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

HEADERS: dict[str, str] = {
    'User-Agent': (
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        'AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/125.0.0.0 Safari/537.36'
    ),
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'en-IN,en;q=0.9,hi;q=0.8',
    'Accept-Encoding': 'gzip, deflate, br',
}

# Job portals to search on (via Google site: search)
JOB_SITES: list[dict] = [
    {
        'name': 'Naukri',
        'site': 'naukri.com',
        'link_pattern': r'naukri\.com',
    },
    {
        'name': 'LinkedIn',
        'site': 'linkedin.com/jobs',
        'link_pattern': r'linkedin\.com/jobs',
    },
    {
        'name': 'Indeed',
        'site': 'indeed.com',
        'link_pattern': r'indeed\.com',
    },
    {
        'name': 'Foundit',
        'site': 'foundit.in',
        'link_pattern': r'foundit\.in',
    },
]


def _build_google_query(role: str, location: str, site: str = '') -> str:
    """
    Google search query banao (Build Google search query)
    
    Args:
        role: Job title to search
        location: City or 'remote'
        site: Optional site filter (e.g., 'naukri.com')
    
    Returns:
        Google search query string
    """
    query_parts = [f'"{role}"', 'jobs']
    
    if location and location.lower() != 'remote':
        query_parts.append(f'in {location}')
    elif location.lower() == 'remote':
        query_parts.append('remote')
    
    query_parts.append(f'{EXPERIENCE_YEARS} years experience')
    
    if site:
        query_parts.append(f'site:{site}')
    
    # Add freshness filter - only recent results
    query_parts.append('after:today-7d')
    
    return ' '.join(query_parts)


def _parse_google_result(title: str, link: str, snippet: str, source: str) -> Optional[Job]:
    """
    Google search result se Job object banao (Create Job from Google search result)
    
    Args:
        title: Search result title
        link: URL of the job
        snippet: Description snippet from Google
        source: Which job site (Naukri/LinkedIn/Indeed)
    
    Returns:
        Job object or None
    """
    try:
        if not title or not link:
            return None
        
        # Clean the title - remove site name suffixes
        clean_title = re.sub(
            r'\s*[-|]\s*(Naukri\.com|LinkedIn|Indeed|Foundit|Monster).*$',
            '', title, flags=re.IGNORECASE
        ).strip()
        
        # Try to extract company from title
        # Common patterns: "Role - Company" or "Role at Company" or "Role | Company"
        company = 'Unknown Company'
        title_match = re.match(r'^(.+?)\s*[-|–]\s*(.+?)(?:\s*[-|]\s*.+)?$', clean_title)
        if title_match:
            clean_title = title_match.group(1).strip()
            company = title_match.group(2).strip()
        else:
            at_match = re.match(r'^(.+?)\s+at\s+(.+)$', clean_title, re.IGNORECASE)
            if at_match:
                clean_title = at_match.group(1).strip()
                company = at_match.group(2).strip()
        
        # Try to extract location from snippet
        location = 'Not Specified'
        loc_patterns = [
            r'(?:Location|Place|City)[:\s]+([^.\n,]+)',
            r'(?:in|at)\s+([\w\s]+(?:Delhi|NCR|Noida|Lucknow|Bangalore|Mumbai|Remote|Hyderabad|Pune|Gurgaon|Gurugram))',
        ]
        for pattern in loc_patterns:
            loc_match = re.search(pattern, snippet, re.IGNORECASE)
            if loc_match:
                location = loc_match.group(1).strip()
                break
        
        # Try to extract salary from snippet
        salary = 'Not Disclosed'
        salary_match = re.search(
            r'(?:₹|Rs\.?|INR)\s*[\d,.]+\s*[-–to]+\s*(?:₹|Rs\.?|INR)?\s*[\d,.]+(?:\s*(?:LPA|PA|per annum|lakh|L))?',
            snippet, re.IGNORECASE
        )
        if salary_match:
            salary = salary_match.group(0).strip()
        
        # Try to extract experience
        experience = f'{EXPERIENCE_YEARS} years'
        exp_match = re.search(r'(\d+)\s*[-–to]+\s*(\d+)\s*(?:years?|yrs?)', snippet, re.IGNORECASE)
        if exp_match:
            experience = f'{exp_match.group(1)}-{exp_match.group(2)} years'
        
        # Extract skills from snippet
        all_skill_keywords = [
            'sql', 'python', 'power bi', 'powerbi', 'tableau', 'excel',
            'pandas', 'numpy', 'etl', 'data visualization', 'analytics',
            'bi', 'agile', 'scrum', 'jira', 'machine learning', 'ml',
            'data modeling', 'reporting', 'dashboard', 'r programming',
            'sas', 'spark', 'hadoop', 'aws', 'azure', 'gcp'
        ]
        snippet_lower = snippet.lower()
        skills = [s for s in all_skill_keywords if s in snippet_lower]
        
        # Check if it looks like an expired job
        expired_keywords = ['expired', 'closed', 'no longer', 'not accepting']
        is_expired = any(kw in snippet_lower for kw in expired_keywords)
        
        return Job(
            title=clean_title if clean_title else title,
            company=company,
            location=location,
            salary=salary,
            experience=experience,
            skills=skills,
            description=snippet,
            apply_link=link,
            source=source,
            posted_date='Recent',
            is_expired=is_expired,
        )
    except Exception as e:
        logger.error(f"Google result parse error: {e}")
        return None


def _google_search(query: str, num_results: int = 10) -> list[dict]:
    """
    Google search karo aur results lo (Perform Google search and get results)
    
    Uses direct HTTP requests to Google search.
    
    Args:
        query: Search query string
        num_results: Max number of results to fetch
    
    Returns:
        List of dicts with 'title', 'link', 'snippet' keys
    """
    results = []
    
    try:
        # Use googlesearch-python library
        from googlesearch import search as gsearch
        
        search_results = gsearch(
            query,
            num_results=num_results,
            lang='en',
            region='in',
            advanced=True  # Get title + description
        )
        
        for result in search_results:
            results.append({
                'title': result.title or '',
                'link': result.url or '',
                'snippet': result.description or '',
            })
        
    except ImportError:
        logger.warning("googlesearch-python library nahi mili, fallback method use kar rahe hain")
        # Fallback: Direct Google search via requests
        try:
            search_url = f"https://www.google.com/search?q={requests.utils.quote(query)}&num={num_results}&gl=in&hl=en"
            response = requests.get(search_url, headers=HEADERS, timeout=15)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'lxml')
            
            for g in soup.select('.g, .tF2Cxc'):
                title_elem = g.select_one('h3')
                link_elem = g.select_one('a[href]')
                snippet_elem = g.select_one('.VwiC3b, .st, .IsZvec')
                
                if title_elem and link_elem:
                    href = link_elem.get('href', '')
                    # Clean Google redirect URLs
                    if href.startswith('/url?q='):
                        href = unquote(href.split('/url?q=')[1].split('&')[0])
                    
                    results.append({
                        'title': title_elem.get_text(strip=True),
                        'link': href,
                        'snippet': snippet_elem.get_text(strip=True) if snippet_elem else '',
                    })
        except Exception as e:
            logger.error(f"Google search fallback failed: {e}")
    
    except Exception as e:
        logger.error(f"Google search error: {e}")
    
    return results


def scrape() -> list[Job]:
    """
    Google Search se jobs aggregate karo - multiple platforms cover hote hain
    (Aggregate jobs from Google Search - covers multiple platforms)
    
    Strategy:
    1. Har job role ke liye Google search karo
    2. Specific job sites pe bhi search karo (Naukri, LinkedIn, Indeed)
    3. Results parse karo aur Job objects banao
    4. Duplicates remove karo
    """
    all_jobs: list[Job] = []
    seen_links: set[str] = set()
    
    logger.info("=" * 50)
    logger.info("Google Jobs scraping shuru (Starting Google Jobs scraping)...")
    logger.info("=" * 50)
    
    try:
        # Approach 1: General Google search for jobs (covers all platforms)
        for title in TARGET_TITLES[:3]:  # Top 3 roles to avoid rate limiting
            for loc_key, loc_config in LOCATIONS.items():
                search_location = loc_config['aliases'][0]
                
                # General search (no site filter - gets all platforms)
                query = _build_google_query(title, search_location)
                logger.info(f"Searching: '{title}' + '{search_location}'...")
                
                # Rate limiting - bahut important hai Google ke liye
                time.sleep(random.uniform(3.0, 6.0))
                
                results = _google_search(query, num_results=15)
                logger.info(f"  → {len(results)} results found")
                
                for result in results:
                    link = result.get('link', '')
                    
                    # Skip non-job links
                    if not link or link in seen_links:
                        continue
                    
                    # Determine source from URL
                    source = 'Other'
                    for site_info in JOB_SITES:
                        if re.search(site_info['link_pattern'], link, re.IGNORECASE):
                            source = site_info['name']
                            break
                    
                    # Skip non-job-portal links
                    if source == 'Other':
                        # Check if it's a job-related page from other sites
                        job_indicators = ['job', 'career', 'opening', 'hiring', 'vacancy']
                        if not any(ind in link.lower() for ind in job_indicators):
                            continue
                        source = 'Google Jobs'
                    
                    job = _parse_google_result(
                        result.get('title', ''),
                        link,
                        result.get('snippet', ''),
                        source
                    )
                    
                    if job and not job.is_expired:
                        seen_links.add(link)
                        all_jobs.append(job)
                
                # Max limit check
                if len(all_jobs) >= MAX_JOBS_PER_SOURCE:
                    logger.info(f"Google: Max limit ({MAX_JOBS_PER_SOURCE}) reached")
                    return all_jobs
        
        # Approach 2: Site-specific searches for additional coverage
        logger.info("\nSite-specific searches shuru kar rahe hain...")
        for site_info in JOB_SITES[:2]:  # Only Naukri and LinkedIn
            for title in TARGET_TITLES[:2]:  # Top 2 roles only
                time.sleep(random.uniform(4.0, 7.0))
                
                query = _build_google_query(title, 'India', site_info['site'])
                logger.info(f"  Searching {site_info['name']}: '{title}'...")
                
                results = _google_search(query, num_results=10)
                
                for result in results:
                    link = result.get('link', '')
                    if not link or link in seen_links:
                        continue
                    
                    job = _parse_google_result(
                        result.get('title', ''),
                        link,
                        result.get('snippet', ''),
                        site_info['name']
                    )
                    
                    if job and not job.is_expired:
                        seen_links.add(link)
                        all_jobs.append(job)
                
                if len(all_jobs) >= MAX_JOBS_PER_SOURCE:
                    break
    
    except Exception as e:
        logger.error(f"Google Jobs scraper fatal error: {e}")
    
    logger.info(f"Google Jobs: Total {len(all_jobs)} unique jobs found")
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
