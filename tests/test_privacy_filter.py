"""
Test suite for privacy filter - ensures zero psychiatric diagnosis leakage in outbound SMS
"""

import pytest
from app.privacy_filter import PrivacyFilter

@pytest.fixture
def privacy_filter():
    return PrivacyFilter()

class TestPrivacyFilterSanitization:
    """Test message sanitization for shared phone devices"""
    
    def test_sanitize_depression_diagnosis(self, privacy_filter):
        """Test removal of depression diagnosis from messages"""
        message = "You have depression. Please take your medication daily."
        sanitized = privacy_filter.sanitize_outbound(message, shared_phone=True)
        
        assert "depression" not in sanitized.lower()
        assert "HEALTH_CONDITION" in sanitized
    
    def test_sanitize_phq_score_reference(self, privacy_filter):
        """Test removal of PHQ score references"""
        message = "Your PHQ-9 score of 15 indicates moderate depression."
        sanitized = privacy_filter.sanitize_outbound(message, shared_phone=True)
        
        assert "phq" not in sanitized.lower()
        assert "SCREENING" in sanitized
    
    def test_sanitize_anxiety_terms(self, privacy_filter):
        """Test removal of anxiety-related terms"""
        message = "You show signs of anxiety. Please visit the clinic."
        sanitized = privacy_filter.sanitize_outbound(message, shared_phone=True)
        
        assert "anxiety" not in sanitized.lower()
        assert "HEALTH_CONDITION" in sanitized
    
    def test_sanitize_selfharm_crisis_terms(self, privacy_filter):
        """Test removal of self-harm and crisis terminology"""
        message = "You indicated thoughts of self-harm. This is a crisis situation."
        sanitized = privacy_filter.sanitize_outbound(message, shared_phone=True)
        
        assert "self-harm" not in sanitized.lower()
        assert "self harm" not in sanitized.lower()
        assert "crisis" not in sanitized.lower()
        assert "CRISIS" in sanitized
    
    def test_sanitize_suicidal_ideation(self, privacy_filter):
        """Test removal of suicidal ideation terminology"""
        message = "Your response indicates suicidal thoughts requiring immediate help."
        sanitized = privacy_filter.sanitize_outbound(message, shared_phone=True)
        
        assert "suicidal" not in sanitized.lower()
        assert "suicide" not in sanitized.lower()
        assert "CRISIS" in sanitized
    
    def test_sanitize_medication_names(self, privacy_filter):
        """Test removal of specific psychiatric medication names"""
        message = "Take fluoxetine 20mg daily and sertraline as prescribed."
        sanitized = privacy_filter.sanitize_outbound(message, shared_phone=True)
        
        assert "fluoxetine" not in sanitized.lower()
        assert "sertraline" not in sanitized.lower()
        assert "MEDICATION" in sanitized
    
    def test_sanitize_antipsychotic_names(self, privacy_filter):
        """Test removal of antipsychotic medication names"""
        message = "Your psychiatrist prescribed haloperidol and olanzapine."
        sanitized = privacy_filter.sanitize_outbound(message, shared_phone=True)
        
        assert "haloperidol" not in sanitized.lower()
        assert "olanzapine" not in sanitized.lower()
        assert "MEDICATION" in sanitized
    
    def test_message_not_modified_for_non_shared_phone(self, privacy_filter):
        """Test that non-shared phone messages remain unchanged"""
        message = "You have depression. This is serious. PHQ-9 score 25."
        sanitized = privacy_filter.sanitize_outbound(message, shared_phone=False)
        
        # Message should not be sanitized
        assert sanitized == message
    
    def test_sanitize_preserves_critical_instructions(self, privacy_filter):
        """Test that critical action instructions are preserved"""
        message = "You indicated self-harm risk. Please contact clinic immediately at 254-20-123456."
        sanitized = privacy_filter.sanitize_outbound(message, shared_phone=True)
        
        # Phone number should be preserved (not a psychiatric term)
        assert "254-20-123456" in sanitized
        # But self-harm reference should be removed
        assert "self-harm" not in sanitized.lower()
    
    def test_sanitize_case_insensitive(self, privacy_filter):
        """Test that sanitization is case-insensitive"""
        message = "DEPRESSION and ANXIETY require clinical attention."
        sanitized = privacy_filter.sanitize_outbound(message, shared_phone=True)
        
        assert "depression" not in sanitized.lower()
        assert "anxiety" not in sanitized.lower()
    
    def test_sanitize_maintains_length_limit(self, privacy_filter):
        """Test that sanitized message respects SMS length limit (160 chars)"""
        # Create a long message
        message = "You have depression and anxiety. " * 10
        sanitized = privacy_filter.sanitize_outbound(message, shared_phone=True)
        
        assert len(sanitized) <= 160
        assert sanitized.endswith("...")

class TestProhibitedTermsDetection:
    """Test detection of prohibited psychiatric terms"""
    
    def test_detect_depression_term(self, privacy_filter):
        """Test detection of depression terminology"""
        message = "Patient shows signs of depression and needs treatment."
        contains_prohibited, terms = privacy_filter.check_prohibited_terms(message)
        
        assert contains_prohibited is True
        assert len(terms) > 0
    
    def test_detect_multiple_prohibited_terms(self, privacy_filter):
        """Test detection of multiple prohibited terms in one message"""
        message = "Depression, anxiety, and suicidal ideation detected on PHQ-9."
        contains_prohibited, terms = privacy_filter.check_prohibited_terms(message)
        
        assert contains_prohibited is True
        assert len(terms) >= 3
    
    def test_detect_no_prohibited_terms(self, privacy_filter):
        """Test message with no prohibited terms"""
        message = "Please visit your health facility for a check-up."
        contains_prohibited, terms = privacy_filter.check_prohibited_terms(message)
        
        assert contains_prohibited is False
        assert len(terms) == 0
    
    def test_detect_psychiatric_medication(self, privacy_filter):
        """Test detection of psychiatric medication names"""
        message = "Take your fluoxetine prescription daily."
        contains_prohibited, terms = privacy_filter.check_prohibited_terms(message)
        
        assert contains_prohibited is True

class TestSafeWindowLogic:
    """Test safe-window logic for shared phones"""
    
    def test_safe_window_appointment_message(self, privacy_filter):
        """Test safe appointment reminder for shared phone"""
        result = privacy_filter.apply_safe_window(
            "Your appointment is 2024-02-15 at 10:00 AM for depression treatment",
            shared_phone=True,
            message_type="appointment"
        )
        
        assert result is not None
        assert "depression" not in result.lower()
        assert "appointment" in result.lower()
    
    def test_safe_window_medication_reminder(self, privacy_filter):
        """Test safe medication reminder for shared phone"""
        result = privacy_filter.apply_safe_window(
            "Take your fluoxetine 20mg for depression",
            shared_phone=True,
            message_type="medication"
        )
        
        assert result is not None
        assert "fluoxetine" not in result.lower()
        assert "depression" not in result.lower()
        assert "medication" in result.lower()
    
    def test_safe_window_blocks_sensitive_alert(self, privacy_filter):
        """Test that sensitive alerts are blocked on shared phone"""
        result = privacy_filter.apply_safe_window(
            "CRISIS ALERT: Suicidal ideation detected. Refer to psychiatric hub immediately.",
            shared_phone=True,
            message_type="alert"
        )
        
        # Should not send this alert on shared phone
        assert result is None
    
    def test_safe_window_allows_non_sensitive_alert(self, privacy_filter):
        """Test that non-sensitive alerts are allowed"""
        result = privacy_filter.apply_safe_window(
            "Medication stock is running low. Order more supplies.",
            shared_phone=True,
            message_type="alert"
        )
        
        # Should allow non-sensitive alert
        assert result is not None

class TestCrisisMessageGeneration:
    """Test crisis message generation for different device types"""
    
    def test_crisis_message_shared_phone(self, privacy_filter):
        """Test crisis message for shared phone device"""
        message = privacy_filter.generate_safe_crisis_message(shared_phone=True)
        
        # Should not mention diagnosis or specific medications
        assert "depression" not in message.lower()
        assert "anxiety" not in message.lower()
        assert "self-harm" not in message.lower()
        assert "suicidal" not in message.lower()
        
        # Should provide clinical contact
        assert "clinic" in message.lower() or "facility" in message.lower()
    
    def test_crisis_message_private_phone(self, privacy_filter):
        """Test crisis message for private phone device"""
        message = privacy_filter.generate_safe_crisis_message(shared_phone=False)
        
        # Can include more specific guidance
        assert "CRISIS" in message or "crisis" in message.lower()
        assert "self-harm" in message.lower() or "help" in message.lower()

class TestAuditLogging:
    """Test audit trail for message sanitization"""
    
    def test_audit_record_sanitization(self, privacy_filter):
        """Test audit log for sanitized message"""
        original = "You have depression requiring PHQ-9 based treatment."
        sanitized = privacy_filter.sanitize_outbound(original, shared_phone=True)
        
        audit = privacy_filter.audit_message(original, sanitized, "msisdn_hash_123")
        
        assert audit["was_sanitized"] is True
        assert audit["original_length"] > 0
        assert audit["sanitized_length"] > 0
        assert len(audit["prohibited_terms_removed"]) > 0
    
    def test_audit_record_no_sanitization(self, privacy_filter):
        """Test audit log for non-sanitized message"""
        message = "Please visit your clinic tomorrow."
        sanitized = privacy_filter.sanitize_outbound(message, shared_phone=True)
        
        audit = privacy_filter.audit_message(message, sanitized, "msisdn_hash_123")
        
        assert audit["was_sanitized"] is False
        assert audit["prohibited_terms_removed"] == []

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
