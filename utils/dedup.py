"""
Deduplication & Filtering Module - Duplicate jobs hatao aur expired filter karo
Yeh module ensure karta hai ki same job do baar na dikhe
"""

import logging
from typing import List

from models import Job

logger = logging.getLogger(__name__)


def deduplicate_jobs(jobs: list[Job]) -> list[Job]:
    """
    Duplicate jobs remove karo based on title+company combination aur apply_link
    
    Duplicate check do tarike se hota hai:
    1. Title + Company combination (normalized) - same job alag platforms pe
    2. Apply Link - same link do baar nahi aana chahiye
    
    Args:
        jobs: List of Job objects (may contain duplicates)
        
    Returns:
        List of unique Job objects
    """
    seen: set[str] = set()
    unique_jobs: list[Job] = []
    duplicates_removed: int = 0
    
    for job in jobs:
        # Title + Company se ek unique key banao (normalized)
        key: str = f"{job.title.lower().strip()}|{job.company.lower().strip()}"
        link_key: str = job.apply_link.strip().lower()
        
        # Check karo ki yeh key ya link pehle dekha hai ya nahi
        if key not in seen and (not link_key or link_key not in seen):
            seen.add(key)
            if link_key:
                seen.add(link_key)
            unique_jobs.append(job)
        else:
            duplicates_removed += 1
    
    if duplicates_removed > 0:
        logger.info(f"🔄 Deduplication: {duplicates_removed} duplicate jobs removed")
    
    return unique_jobs


def filter_expired(jobs: list[Job]) -> list[Job]:
    """
    Expired jobs remove karo
    
    Jo jobs expire ho chuki hain unhe filter out karo
    (is_expired flag Job model mein set hota hai)
    
    Args:
        jobs: List of all Job objects
        
    Returns:
        List of non-expired Job objects
    """
    active_jobs: list[Job] = [j for j in jobs if not j.is_expired]
    expired_count: int = len(jobs) - len(active_jobs)
    
    if expired_count > 0:
        logger.info(f"⏰ Filtering: {expired_count} expired jobs removed")
    
    return active_jobs
