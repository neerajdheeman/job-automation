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


def filter_by_experience(jobs: list[Job], max_exp: int = 3) -> list[Job]:
    """
    Zyada experience wali jobs filter karo
    (Filter out jobs requiring more experience than user has)
    
    Example: max_exp=3 means only keep jobs where minimum required exp <= 3 years
    - "0-2 years" ✅ (min=0, <= 3)
    - "1-3 years" ✅ (min=1, <= 3)
    - "2-5 years" ✅ (min=2, <= 3, user can apply)
    - "4-6 years" ❌ (min=4, > 3)
    - "5+ years"  ❌ (min=5, > 3)
    - "Not Specified" ✅ (keep, might be relevant)
    
    Args:
        jobs: List of Job objects
        max_exp: Maximum experience years user has (default 3)
    
    Returns:
        List of filtered Job objects
    """
    import re
    
    filtered: list[Job] = []
    removed: int = 0
    
    for job in jobs:
        exp_text = job.experience.lower().strip()
        
        # "Not Specified" ya empty — keep karo (might be relevant)
        if not exp_text or exp_text in ('not specified', 'not mentioned', ''):
            filtered.append(job)
            continue
        
        # Numbers extract karo experience string se
        numbers = re.findall(r'(\d+)', exp_text)
        
        if not numbers:
            # Koi number nahi mila — keep karo
            filtered.append(job)
            continue
        
        # Minimum required experience check karo
        min_required = int(numbers[0])  # Pehla number = minimum exp
        
        if min_required <= max_exp:
            filtered.append(job)
        else:
            removed += 1
            logger.debug(f"Exp filter: Removed '{job.title}' (requires {job.experience})")
    
    if removed > 0:
        logger.info(f"📋 Experience filter: {removed} jobs removed (required > {max_exp} years)")
    
    return filtered
