"""
Google Sheets Writer Module - Jobs ko Google Sheet mein likho
Apps Script web app ke through data bhejta hai Google Sheet mein

Setup:
1. Google Sheet mein Apps Script paste karo (apps_script.js dekho)
2. Deploy karo as Web App
3. URL ko APPS_SCRIPT_URL environment variable mein set karo
"""

import requests
import logging
import os
from typing import Any

from models import Job

logger = logging.getLogger(__name__)


class GoogleSheetWriter:
    """Google Sheet mein jobs likhne ka class - Apps Script web app ke through"""
    
    def __init__(self) -> None:
        # Apps Script web app URL (environment variable ya .env se)
        self.web_app_url: str = os.environ.get('APPS_SCRIPT_URL', '')
        
        if not self.web_app_url:
            logger.warning("⚠️ APPS_SCRIPT_URL environment variable set nahi hai!")
    
    def write_jobs(self, jobs: list[Job]) -> bool:
        """
        Jobs data ko Google Sheet mein bhejo Apps Script web app ke through
        
        Yeh method:
        1. Jobs ko rows mein convert karta hai (to_row() method se)
        2. POST request bhejta hai Apps Script web app ko
        3. Response check karta hai success ya failure
        
        Args:
            jobs: List of Job objects to write
            
        Returns:
            True agar successfully write hua, False otherwise
        """
        # URL check karo - bina URL ke kuch nahi hoga
        if not self.web_app_url:
            logger.error('❌ APPS_SCRIPT_URL environment variable set nahi hai!')
            logger.error('   Setup guide ke liye README_SETUP.md padho')
            return False
        
        if not jobs:
            logger.warning("⚠️ Koi jobs nahi hain write karne ke liye")
            return True
        
        # Jobs ko rows mein convert karo (list of lists)
        rows: list[list[Any]] = [job.to_row() for job in jobs]
        
        # Payload banao - Apps Script yeh format expect karta hai
        payload: dict[str, Any] = {
            'action': 'append',   # append = naye rows add karo
            'data': rows          # actual job data
        }
        
        try:
            logger.info(f"📤 Sending {len(rows)} jobs to Google Sheet...")
            
            # POST request bhejo Apps Script web app ko
            response = requests.post(
                self.web_app_url,
                json=payload,
                headers={'Content-Type': 'application/json'},
                timeout=30  # 30 second timeout - Apps Script slow ho sakta hai
            )
            
            # Response check karo
            if response.status_code == 200:
                result: dict = response.json()
                rows_added: int = result.get('rowsAdded', 0)
                logger.info(f"✅ Successfully wrote {rows_added} jobs to Google Sheet")
                
                if rows_added < len(rows):
                    skipped: int = len(rows) - rows_added
                    logger.info(f"   ℹ️ {skipped} duplicate jobs skipped (already in sheet)")
                
                return True
            else:
                logger.error(
                    f"❌ Failed to write to sheet: "
                    f"Status {response.status_code} - {response.text}"
                )
                return False
                
        except requests.exceptions.Timeout:
            logger.error("❌ Google Sheet request timed out (30s). Please try again.")
            return False
        except requests.exceptions.ConnectionError:
            logger.error("❌ Internet connection nahi hai! Check your network.")
            return False
        except Exception as e:
            logger.error(f"❌ Error writing to Google Sheet: {e}")
            return False
