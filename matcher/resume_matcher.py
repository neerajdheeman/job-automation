"""
Resume Matcher Module - Job ko resume ke skills se match karta hai
Yeh module har job ka match score calculate karta hai based on:
- Skills match (50% weight)
- Title match (30% weight)  
- Location match (20% weight)
"""

import logging
from typing import List

# Models aur config se import (dusre agent bana raha hai)
from models import Job
from config import RESUME_SKILLS, TARGET_TITLES, LOCATIONS

logger = logging.getLogger(__name__)


class ResumeMatcher:
    """Resume ke against jobs ko match karta hai aur score deta hai"""
    
    def __init__(self) -> None:
        # Saari resume skills ko ek set mein combine karo (lowercase mein)
        self.all_skills: set[str] = set()
        for category_skills in RESUME_SKILLS.values():
            self.all_skills.update(s.lower() for s in category_skills)
        
        # Target titles ko lowercase mein store karo
        self.target_titles: list[str] = [t.lower() for t in TARGET_TITLES]
        
        logger.info(f"ResumeMatcher initialized - {len(self.all_skills)} skills, {len(self.target_titles)} target titles loaded")
    
    def calculate_match(self, job: Job) -> Job:
        """
        Match score calculate karo aur job object update karo
        
        Scoring breakdown:
        - Skills match: 50% weight (kitni skills match hui)
        - Title match: 30% weight (job title match hua ya nahi)
        - Location match: 20% weight (location preference ke hisaab se)
        
        Args:
            job: Job object jiska score calculate karna hai
            
        Returns:
            Updated Job object with match_score and matched_skills
        """
        try:
            # Job ka poora text combine karo for matching
            job_text = f"{job.title} {job.description} {' '.join(job.skills)}".lower()
            
            # Skills match (50% weight) - kitni skills job mein milti hain
            matched: list[str] = [skill for skill in self.all_skills if skill in job_text]
            # 30% skills match karna kaafi hai full score ke liye
            skills_score: float = min((len(matched) / max(len(self.all_skills) * 0.3, 1)) * 50, 50)
            
            # Title match (30% weight) - kya job title target titles mein se hai
            title_lower: str = job.title.lower()
            title_score: float = 30 if any(t in title_lower for t in self.target_titles) else 0
            
            # Location match (20% weight) - location preference check karo
            location_score: float = self._get_location_score(job.location)
            
            # Final score calculate karo
            job.match_score = round(skills_score + title_score + location_score, 1)
            job.matched_skills = sorted(matched)
            
            logger.debug(
                f"Match: {job.title} @ {job.company} | "
                f"Skills: {skills_score:.1f} + Title: {title_score:.1f} + "
                f"Location: {location_score:.1f} = {job.match_score:.1f}%"
            )
            
            return job
            
        except Exception as e:
            # Agar koi error aaye toh 0 score de do, crash mat karo
            logger.error(f"Error calculating match for {job.title}: {e}")
            job.match_score = 0.0
            job.matched_skills = []
            return job
    
    def _get_location_score(self, location: str) -> float:
        """
        Location ke basis pe score do
        
        Config mein har location ka score aur aliases defined hain
        Jaise: Remote = 20, Bangalore = 18, Delhi = 15, etc.
        
        Args:
            location: Job ki location string
            
        Returns:
            Location score (0-20)
        """
        loc_lower: str = location.lower()
        
        for loc_config in LOCATIONS.values():
            # Check karo ki koi alias match hota hai ya nahi
            if any(alias in loc_lower for alias in loc_config['aliases']):
                return loc_config['score']
        
        # Agar koi location match nahi hui toh 0 score
        return 0
