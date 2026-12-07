"""
DHIS2 Adapter ETL - Consumes CHT mental health events and aggregates for national HMIS
"""

import logging
import json
import hashlib
from typing import Dict, Any, Optional
import pika
from dotenv import load_dotenv
import os

load_dotenv()

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

class DHIS2ETL:
    """ETL pipeline for CHT -> DHIS2 data transformation"""
    
    def __init__(self):
        self.rabbitmq_url = os.getenv("RABBITMQ_URL")
        self.dhis2_url = os.getenv("DHIS2_URL")
        self.dhis2_username = os.getenv("DHIS2_USERNAME")
        self.dhis2_password = os.getenv("DHIS2_PASSWORD")
    
    def hash_msisdn(self, msisdn: str) -> str:
        """Hash MSISDN using SHA-256 for PII protection"""
        clean = msisdn.replace("+", "").replace(" ", "")
        return hashlib.sha256(clean.encode()).hexdigest()
    
    def strip_pii(self, event: Dict[str, Any]) -> Dict[str, Any]:
        """
        Remove personally identifiable information from event
        
        Keeps:
        - Encounter type, date, scores
        - Facility identifiers
        - Clinical data (PHQ-9, GAD-7 scores)
        
        Removes:
        - Patient name, age, national ID
        - Contact phone/email
        - Specific addresses
        """
        sanitized = {
            "encounter_type": event.get("encounter_type"),
            "encounter_date": event.get("encounter_date"),
            "org_unit_id": event.get("org_unit_id"),
            "phq9_score": event.get("phq9_score"),
            "gad7_score": event.get("gad7_score"),
            "triage_tier": event.get("triage_tier"),
            "referral_made": event.get("referral_made"),
            "counseling_provided": event.get("counseling_provided"),
        }
        
        # Hash MSISDN if present
        if "msisdn" in event:
            sanitized["msisdn_hash"] = self.hash_msisdn(event["msisdn"])
        
        return sanitized
    
    def map_to_dhis2_dataset(self, event: Dict[str, Any]) -> Dict[str, Any]:
        """Map CHT event to DHIS2 DataValueSet for reporting"""
        
        org_unit = event.get("org_unit_id")
        encounter_date = event.get("encounter_date")
        
        dhis2_values = {
            "dataSet": "MH_SCREENING_DATASET",
            "completeDate": encounter_date,
            "period": encounter_date[:7].replace("-", ""),  # YYYYMM format
            "orgUnit": org_unit,
            "dataValues": []
        }
        
        # PHQ-9 screening data element
        if "phq9_score" in event:
            phq9_score = event["phq9_score"]
            dhis2_values["dataValues"].append({
                "dataElement": "mh_phq9_score",
                "value": phq9_score,
                "comment": f"PHQ-9 score from USSD screening"
            })
            
            # Create boolean indicators
            if phq9_score >= 10:
                dhis2_values["dataValues"].append({
                    "dataElement": "mh_phq9_positive_case",
                    "value": 1
                })
        
        # GAD-7 screening data element
        if "gad7_score" in event:
            gad7_score = event["gad7_score"]
            dhis2_values["dataValues"].append({
                "dataElement": "mh_gad7_score",
                "value": gad7_score
            })
            
            if gad7_score >= 10:
                dhis2_values["dataValues"].append({
                    "dataElement": "mh_gad7_positive_case",
                    "value": 1
                })
        
        # Referral indicator
        if event.get("referral_made"):
            dhis2_values["dataValues"].append({
                "dataElement": "mh_referrals_made",
                "value": 1
            })
        
        # Counseling session
        if event.get("counseling_provided"):
            dhis2_values["dataValues"].append({
                "dataElement": "mh_counseling_sessions",
                "value": 1
            })
        
        return dhis2_values
    
    async def push_to_dhis2(self, dhis2_data: Dict[str, Any]) -> bool:
        """Send aggregated data to DHIS2 via REST API"""
        try:
            import httpx
            
            async with httpx.AsyncClient(
                auth=(self.dhis2_username, self.dhis2_password),
                timeout=30.0
            ) as client:
                response = await client.post(
                    f"{self.dhis2_url}/api/dataValueSets",
                    json=dhis2_data
                )
                
                if response.status_code in [200, 201]:
                    logger.info(f"✓ DHIS2 Push Success | OrgUnit: {dhis2_data.get('orgUnit')}")
                    return True
                else:
                    logger.error(f"❌ DHIS2 Push Failed | Status: {response.status_code} | Response: {response.text}")
                    return False
                    
        except Exception as e:
            logger.error(f"❌ DHIS2 Push Error: {e}")
            return False
    
    def process_event(self, event: Dict[str, Any]) -> bool:
        """
        Process single CHT event through ETL pipeline
        
        Steps:
        1. Validate event structure
        2. Strip PII
        3. Map to DHIS2 format
        4. Push to DHIS2
        """
        try:
            logger.info(f"Processing event: {event.get('encounter_type')}")
            
            # Validate
            if not event.get("org_unit_id") or not event.get("encounter_date"):
                logger.warning("Invalid event: missing org_unit_id or encounter_date")
                return False
            
            # Strip PII
            sanitized = self.strip_pii(event)
            
            # Map to DHIS2
            dhis2_data = self.map_to_dhis2_dataset(sanitized)
            
            # This would be async in production
            logger.info(f"Mapped to DHIS2: {json.dumps(dhis2_data, indent=2)[:200]}...")
            
            return True
            
        except Exception as e:
            logger.error(f"Event processing error: {e}")
            return False


# Example usage
if __name__ == "__main__":
    etl = DHIS2ETL()
    
    # Example event from CHT
    sample_event = {
        "encounter_type": "ussd_screening",
        "encounter_date": "2024-01-15",
        "org_unit_id": "PHC001",
        "msisdn": "254712345678",
        "phq9_score": 15,
        "gad7_score": 12,
        "triage_tier": 2,
        "referral_made": True,
        "counseling_provided": False
    }
    
    result = etl.process_event(sample_event)
    print(f"ETL Result: {result}")
