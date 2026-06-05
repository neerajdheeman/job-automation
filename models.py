"""
models.py - Data Models for Job Automation
Job ka data structure define karta hai (Defines the data structure for a Job)
"""

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Job:
    """
    Ek job listing ka complete representation (Complete representation of a job listing)
    
    Scrapers se data aata hai, matcher score deta hai,
    aur to_row() Google Sheet mein likhne ke liye use hota hai.
    (Data comes from scrapers, matcher gives score,
    and to_row() is used to write to Google Sheet.)
    """
    title: str
    company: str
    location: str
    salary: str  # 'Not Disclosed' agar available nahi hai (if not available)
    experience: str  # e.g., '2-4 years'
    skills: list[str] = field(default_factory=list)
    description: str = ''
    apply_link: str = ''
    source: str = ''  # 'Naukri', 'Indeed', 'TimesJobs'
    posted_date: str = ''  # Job kab post hui thi (When the job was posted)
    found_date: str = field(default_factory=lambda: datetime.now().strftime('%d-%b-%Y'))
    match_score: float = 0.0
    matched_skills: list[str] = field(default_factory=list)
    is_expired: bool = False

    def to_row(self) -> list:
        """
        Google Sheet ke liye row mein convert karo (Convert to Google Sheet row)
        
        Returns:
            list: Sheet columns ke order mein values
                  [Date Found, Title, Company, Location, Salary,
                   Experience, Match Score, Skills Matched, Source,
                   Apply Link, Status]
        """
        return [
            self.found_date,
            self.title,
            self.company,
            self.location,
            self.salary,
            self.experience,
            f'{self.match_score:.0f}%',
            ', '.join(self.matched_skills),
            self.source,
            self.apply_link,
            ''  # Status column - manually fill karenge (will be filled manually)
        ]

    def __repr__(self) -> str:
        return (
            f"Job(title='{self.title}', company='{self.company}', "
            f"source='{self.source}', match={self.match_score:.0f}%)"
        )
