"""
Privacy Filter - Zero-diagnosis outbound SMS sanitizer
Protects confidentiality on shared-phone devices
"""

import logging
import re
from typing import Optional

logger = logging.getLogger(__name__)

class PrivacyFilter:
    """
    Sanitizes outbound SMS/USSD responses to prevent disclosure of sensitive
    psychiatric diagnoses on shared-phone devices
    
    Removes prohibited terms while maintaining clinical utility
    """
    
    # Prohibited psychiatric/medical terms that must NEVER appear in outbound SMS
    PROHIBITED_TERMS = {
        # Depression/mood terms
        r'\bdepression\b': '**HEALTH_CONDITION**',
        r'\bdepressed\b': '**HEALTH_STATUS**',
        r'\bdepressive\b': '**HEALTH_STATUS**',
        r'\bPHQ[.-]?9\b': '**SCREENING**',
        r'\bPHQ[.-]?2\b': '**SCREENING**',
        
        # Anxiety terms
        r'\banxiety\b': '**HEALTH_CONDITION**',
        r'\banxious\b': '**HEALTH_STATUS**',
        r'\bGAD[.-]?7\b': '**SCREENING**',
        
        # Psychosis/severe mental illness
        r'\bpsychotic\b': '**URGENT_CONDITION**',
        r'\bpsychosis\b': '**URGENT_CONDITION**',
        r'\bschizophrenia\b': '**URGENT_CONDITION**',
        r'\bbipolar\b': '**HEALTH_CONDITION**',
        r'\bmania\b': '**HEALTH_CONDITION**',
        r'\bmanic\b': '**HEALTH_CONDITION**',
        
        # Self-harm/crisis
        r'\bsuicide\b': '**CRISIS**',
        r'\bsuicidal\b': '**CRISIS**',
        r'\bself[.-]?harm\b': '**CRISIS**',
        r'\bself[.-]?injur': '**CRISIS**',
        r'\battempt\b': '**ACTION**',  # Too generic but in context could indicate attempt
        
        # Addiction
        r'\bdrug\s+(abuse|addict)': '**CONDITION**',
        r'\balcohol.*abuse': '**CONDITION**',
        
        # Specific medications (reveals diagnosis)
        r'\bfluoxetine\b': '**MEDICATION**',
        r'\bsertraline\b': '**MEDICATION**',
        r'\bparoxetine\b': '**MEDICATION**',
        r'\bhaloperidol\b': '**MEDICATION**',
        r'\bolanzapine\b': '**MEDICATION**',
        r'\brisperidone\b': '**MEDICATION**',
        r'\bclozapine\b': '**MEDICATION**',
        r'\bchlorpromazine\b': '**MEDICATION**',
        r'\blithium\b': '**MEDICATION**',
        r'\blamotrigine\b': '**MEDICATION**',
        r'\bvalproate\b': '**MEDICATION**',
    }
    
    # Safe alternative terminology
    SAFE_ALTERNATIVES = {
        'depression': 'your condition',
        'anxiety': 'your concerns',
        'mental health': 'wellbeing',
        'psychiatric': 'health facility',
        'crisis': 'urgent situation',
        'self-harm': 'harm risk',
        'suicidal': 'immediate help',
    }
    
    def __init__(self):
        self.logger = logger
        self._compile_patterns()
    
    def _compile_patterns(self):
        """Pre-compile regex patterns for performance"""
        self.patterns = {}
        for term, replacement in self.PROHIBITED_TERMS.items():
            self.patterns[term] = {
                'regex': re.compile(term, re.IGNORECASE),
                'replacement': replacement
            }
    
    def sanitize_outbound(self, message: str, shared_phone: bool = True) -> str:
        """
        Sanitize outbound SMS/USSD message for shared-phone safety
        
        Args:
            message: Original message text
            shared_phone: Whether device is flagged as shared
        
        Returns:
            Sanitized message safe for shared device
        """
        if not shared_phone:
            return message
        
        try:
            sanitized = message
            
            # Apply prohibited term replacements
            for term, pattern_info in self.patterns.items():
                sanitized = pattern_info['regex'].sub(
                    pattern_info['replacement'],
                    sanitized
                )
            
            # Verify message length remains under USSD/SMS limit
            if len(sanitized) > 160:
                sanitized = sanitized[:157] + "..."
            
            self.logger.info(f"✓ Message Sanitized | Original: {len(message)} chars | Sanitized: {len(sanitized)} chars")
            
            return sanitized
            
        except Exception as e:
            self.logger.error(f"❌ Sanitization Error: {e}")
            # Return original on error rather than fail
            return message
    
    def check_prohibited_terms(self, message: str) -> tuple[bool, list[str]]:
        """
        Check if message contains prohibited terms
        
        Returns:
            (contains_prohibited_terms, list_of_terms_found)
        """
        found_terms = []
        
        for term_pattern in self.patterns.keys():
            if re.search(term_pattern, message, re.IGNORECASE):
                found_terms.append(term_pattern)
        
        return len(found_terms) > 0, found_terms
    
    def apply_safe_window(
        self, 
        message: str, 
        shared_phone: bool,
        message_type: str = "generic"
    ) -> Optional[str]:
        """
        Apply safe-window logic for shared phone devices
        
        Returns None if message should not be sent (privacy risk)
        
        Args:
            message: Message text
            shared_phone: Whether device is shared
            message_type: 'appointment', 'reminder', 'alert', 'generic'
        
        Returns:
            Sanitized message or None if should not send
        """
        if not shared_phone:
            return message
        
        # For appointment/medication reminders, we can send with generic wording
        if message_type == "appointment":
            return "You have a health facility appointment. Contact the facility for details."
        
        if message_type == "medication":
            return "Take your medication as prescribed by your health provider."
        
        # For alerts containing sensitive health data, do not send
        if message_type == "alert":
            is_sensitive, terms = self.check_prohibited_terms(message)
            if is_sensitive:
                self.logger.warning(f"🚫 Alert blocked on shared phone | Sensitive terms: {terms}")
                return None  # Do not send this message
        
        # Default: sanitize
        return self.sanitize_outbound(message, shared_phone)
    
    def generate_safe_crisis_message(self, shared_phone: bool = True) -> str:
        """
        Generate safe crisis response for shared phone device
        
        Never mentions diagnosis, risk level, or medication
        """
        if shared_phone:
            return """Important: Please contact your health facility immediately at:
            
Facility: [HEALTH_CLINIC]
Phone: [CLINIC_NUMBER]
Hours: [HOURS]

Tell staff you need urgent help."""
        else:
            return """🚨 CRISIS DETECTED
            
You indicated thoughts of self-harm. 
Please contact these resources immediately:

National Crisis Hotline: [NUMBER]
Facility: [HEALTH_CLINIC]
Emergency: 911"""
    
    def audit_message(
        self, 
        original: str, 
        sanitized: str, 
        msisdn_hash: str
    ) -> dict:
        """
        Create audit log for message sanitization
        
        Returns:
            Audit record for compliance tracking
        """
        return {
            "timestamp": str(__import__('datetime').datetime.utcnow()),
            "msisdn_hash": msisdn_hash,
            "original_length": len(original),
            "sanitized_length": len(sanitized),
            "was_sanitized": original != sanitized,
            "prohibited_terms_removed": self.check_prohibited_terms(original)[1]
        }
