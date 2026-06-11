"""
Job Automation - Main Orchestrator
===================================
Yeh main script hai jo poora job automation pipeline chalata hai:

1. Naukri, Indeed, TimesJobs se jobs scrape karo
2. Expired jobs filter karo  
3. Duplicate jobs hatao
4. Resume se match karo (score calculate karo)
5. Google Sheet mein likho
6. Top matches dikhao

Daily 8 AM IST pe GitHub Actions se automatically chalta hai
Manual trigger bhi kar sakte ho

Author: Neeraj Dheeman
"""

import logging
import sys
from datetime import datetime
from typing import List

from models import Job

# Logging setup - console mein readable format mein logs dikhao
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger('JobAutomation')


def main() -> None:
    """
    Main function - poora job automation pipeline yahan se chalta hai
    
    Pipeline steps:
    1. Scrape jobs from all sources (Naukri, Indeed, TimesJobs)
    2. Filter expired jobs
    3. Deduplicate jobs
    4. Match with resume & calculate scores
    5. Sort by match score
    6. Write quality matches to Google Sheet
    7. Display top 5 matches
    """
    
    # Banner print karo
    logger.info('=' * 60)
    logger.info(f'🚀 Job Automation Started - {datetime.now().strftime("%d-%b-%Y %H:%M")}')
    logger.info('=' * 60)
    
    # ============================================================
    # Step 1: Saare sources se jobs scrape karo
    # ============================================================
    all_jobs: list[Job] = []
    
    # Scrapers import karo (lazy import - sirf jab zaroorat ho)
    # JSearch = PRIMARY (LinkedIn + Indeed + Glassdoor via RapidAPI - free 200 req/month)
    # Remotive = SECONDARY (Remote jobs - completely free, no API key needed)
    # Naukri = FALLBACK (direct scraping, may get blocked)
    from scrapers.jsearch_scraper import scrape as scrape_jsearch
    from scrapers.remotive_scraper import scrape as scrape_remotive
    from scrapers.naukri_scraper import scrape as scrape_naukri
    
    # Primary scraper pehle, phir secondary ones
    scrapers = [
        ('JSearch (LinkedIn+Indeed+Glassdoor)', scrape_jsearch),
        ('Remotive (Remote Jobs)', scrape_remotive),
        ('Naukri Direct', scrape_naukri),
    ]
    
    for name, scrape_fn in scrapers:
        try:
            logger.info(f'📡 Scraping {name}...')
            jobs: list[Job] = scrape_fn()
            logger.info(f'   ✅ Found {len(jobs)} jobs from {name}')
            all_jobs.extend(jobs)
        except Exception as e:
            # Ek scraper fail hua toh baaki continue karein
            logger.error(f'   ❌ Error scraping {name}: {e}')
    
    logger.info(f'\n📊 Total raw jobs collected: {len(all_jobs)}')
    
    # Agar koi job nahi mili toh exit karo
    if not all_jobs:
        logger.warning('😔 Koi jobs nahi mili kissi bhi source se. Exiting.')
        return
    
    # ============================================================
    # Step 2: Expired jobs aur Zyada Experience filter karo
    # ============================================================
    from utils.dedup import filter_expired, deduplicate_jobs, filter_by_experience
    from config import EXPERIENCE_YEARS
    
    all_jobs = filter_expired(all_jobs)
    logger.info(f'📊 After removing expired: {len(all_jobs)}')
    
    all_jobs = filter_by_experience(all_jobs, EXPERIENCE_YEARS)
    logger.info(f'📊 After experience filter (max {EXPERIENCE_YEARS} yrs): {len(all_jobs)}')
    
    # ============================================================
    # Step 3: Duplicate jobs hatao
    # ============================================================
    all_jobs = deduplicate_jobs(all_jobs)
    logger.info(f'📊 After deduplication: {len(all_jobs)}')
    
    # ============================================================
    # Step 4: Resume se match karo - score calculate karo
    # ============================================================
    from matcher.resume_matcher import ResumeMatcher
    
    matcher = ResumeMatcher()
    all_jobs = [matcher.calculate_match(job) for job in all_jobs]
    
    # ============================================================
    # Step 5: Posting date (latest first) aur match score ke hisaab se sort karo
    # ============================================================
    # datetime already imported at top of file
    def get_sort_key(job):
        dt = datetime.min
        if job.posted_date:
            try:
                dt = datetime.strptime(job.posted_date, '%d-%b-%Y')
            except ValueError:
                pass
        # Primary sort: Latest date first, Secondary sort: Highest match score first
        return (dt, job.match_score)
        
    all_jobs.sort(key=get_sort_key, reverse=True)
    
    # 70% se kam score wali jobs filter karo (quality threshold)
    quality_jobs: list[Job] = [j for j in all_jobs if j.match_score >= 70]
    logger.info(f'📊 Quality matches (>=70%): {len(quality_jobs)}')
    
    if not quality_jobs:
        logger.info('😔 No matching jobs found today. Better luck tomorrow!')
        return
    
    # ============================================================
    # Step 6: Google Sheet mein likho
    # ============================================================
    from sheets.google_sheets import GoogleSheetWriter
    
    writer = GoogleSheetWriter()
    success: bool = writer.write_jobs(quality_jobs)
    
    if success:
        logger.info(f'\n🎉 Successfully added {len(quality_jobs)} jobs to Google Sheet!')
        logger.info(f'📋 Sheet: https://docs.google.com/spreadsheets/d/16nVB2YIWyYgEiNu7nvhLbiyv0zlNojayuct4lfnzT1g')
    else:
        logger.error('❌ Failed to write jobs to Google Sheet')
    
    # ============================================================
    # Step 7: Top 5 matches dikhao
    # ============================================================
    logger.info(f'\n🏆 Top 5 Matches:')
    for i, job in enumerate(quality_jobs[:5], 1):
        logger.info(
            f'  {i}. [{job.match_score:.0f}%] {job.title} @ {job.company} '
            f'({job.location}) - {job.source}'
        )
    
    # Summary footer
    logger.info('\n' + '=' * 60)
    logger.info('✅ Job Automation Completed!')
    logger.info('=' * 60)


if __name__ == '__main__':
    main()
