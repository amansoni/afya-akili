"""
Test suite for USSD PHQ-2/PHQ-9 screening flow and crisis escalation
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch
import json

# Mock Redis for testing
class MockRedis:
    def __init__(self):
        self.data = {}
    
    async def setex(self, key, ttl, value):
        self.data[key] = value
    
    async def get(self, key):
        return self.data.get(key)
    
    async def delete(self, key):
        if key in self.data:
            del self.data[key]
    
    async def expire(self, key, ttl):
        pass
    
    async def close(self):
        pass

@pytest.fixture
def mock_redis():
    return MockRedis()

@pytest.fixture
def mock_session_manager(mock_redis):
    from app.state_machine import SessionManager
    return SessionManager(mock_redis)

@pytest.fixture
def mock_triage_engine():
    from app.triage_engine import TriageEngine
    return TriageEngine()

class TestUSSDFlow:
    """Test USSD PHQ-2/PHQ-9 screening flow"""
    
    @pytest.mark.asyncio
    async def test_session_creation(self, mock_session_manager):
        """Test new USSD session creation"""
        session_id = "sess_12345"
        msisdn = "254712345678"
        
        session = await mock_session_manager.create_session(session_id, msisdn)
        
        assert session is not None
        assert session["session_id"] == session_id
        assert session["stage"] == "phq2_q1"
        assert session["attempts"] == 0
    
    @pytest.mark.asyncio
    async def test_session_persistence(self, mock_session_manager):
        """Test session persistence and TTL"""
        session_id = "sess_12345"
        msisdn = "254712345678"
        
        # Create session
        await mock_session_manager.create_session(session_id, msisdn)
        
        # Retrieve session
        retrieved = await mock_session_manager.get_session(session_id)
        
        assert retrieved is not None
        assert retrieved["session_id"] == session_id
    
    @pytest.mark.asyncio
    async def test_response_storage(self, mock_session_manager):
        """Test storing responses in session"""
        session_id = "sess_12345"
        msisdn = "254712345678"
        
        # Create and update session with response
        await mock_session_manager.create_session(session_id, msisdn)
        result = await mock_session_manager.store_response(session_id, "phq2_q1", 2)
        
        assert result is True
        
        # Verify response was stored
        session = await mock_session_manager.get_session(session_id)
        assert "phq2_q1" in session["responses"]
        assert session["responses"]["phq2_q1"]["value"] == 2

class TestTriageEngine:
    """Test triage assessment algorithms"""
    
    def test_phq2_screening_negative(self, mock_triage_engine):
        """Test PHQ-2 negative screen (score < 3)"""
        phq2_score, proceed_phq9 = mock_triage_engine.triage_phq2(q1=0, q2=1)
        
        assert phq2_score == 1
        assert proceed_phq9 is False
    
    def test_phq2_screening_positive(self, mock_triage_engine):
        """Test PHQ-2 positive screen (score ≥ 3)"""
        phq2_score, proceed_phq9 = mock_triage_engine.triage_phq2(q1=2, q2=2)
        
        assert phq2_score == 4
        assert proceed_phq9 is True
    
    def test_phq9_severity_mild(self, mock_triage_engine):
        """Test PHQ-9 mild depression (score 10-14)"""
        responses = {
            1: 2, 2: 2, 3: 1, 4: 2, 5: 1, 6: 1, 7: 0, 8: 1, 9: 0
        }
        
        phq9_score, severity = mock_triage_engine.triage_phq9(responses)
        
        assert phq9_score == 10
        assert severity == "mild"
    
    def test_phq9_severity_moderate(self, mock_triage_engine):
        """Test PHQ-9 moderate depression (score 15-19)"""
        responses = {
            1: 2, 2: 2, 3: 2, 4: 2, 5: 2, 6: 2, 7: 1, 8: 1, 9: 1
        }
        
        phq9_score, severity = mock_triage_engine.triage_phq9(responses)
        
        assert phq9_score == 15
        assert severity == "moderate"
    
    def test_phq9_severity_severe(self, mock_triage_engine):
        """Test PHQ-9 severe depression (score ≥ 20)"""
        responses = {
            1: 3, 2: 3, 3: 3, 4: 3, 5: 3, 6: 2, 7: 2, 8: 2, 9: 0
        }
        
        phq9_score, severity = mock_triage_engine.triage_phq9(responses)
        
        assert phq9_score == 21
        assert severity == "severe"
    
    def test_item9_selfharm_detection_negative(self, mock_triage_engine):
        """Test Item 9 negative (no self-harm risk)"""
        is_risk, msg = mock_triage_engine.detect_selfharm_risk(item9_response=0)
        
        assert is_risk is False
        assert "not" in msg.lower()
    
    def test_item9_selfharm_detection_passive(self, mock_triage_engine):
        """Test Item 9 passive self-harm ideation"""
        is_risk, msg = mock_triage_engine.detect_selfharm_risk(item9_response=1)
        
        assert is_risk is True
        assert "passive" in msg.lower()
    
    def test_item9_selfharm_detection_active(self, mock_triage_engine):
        """Test Item 9 active self-harm ideation"""
        is_risk, msg = mock_triage_engine.detect_selfharm_risk(item9_response=2)
        
        assert is_risk is True
        assert "active" in msg.lower()
    
    def test_tier_calculation_low_risk(self, mock_triage_engine):
        """Test triage tier 1 (low risk)"""
        from app.triage_engine import TriageTier
        
        tier = mock_triage_engine.calculate_tier(
            phq9_score=5,
            gad7_score=4,
            item9_selfharm=False
        )
        
        assert tier == TriageTier.TIER_1
    
    def test_tier_calculation_moderate_risk(self, mock_triage_engine):
        """Test triage tier 2 (moderate risk)"""
        from app.triage_engine import TriageTier
        
        tier = mock_triage_engine.calculate_tier(
            phq9_score=12,
            gad7_score=11,
            item9_selfharm=False
        )
        
        assert tier == TriageTier.TIER_2
    
    def test_tier_calculation_high_risk_score(self, mock_triage_engine):
        """Test triage tier 3 (high risk - high score)"""
        from app.triage_engine import TriageTier
        
        tier = mock_triage_engine.calculate_tier(
            phq9_score=25,
            gad7_score=20,
            item9_selfharm=False
        )
        
        assert tier == TriageTier.TIER_3
    
    def test_tier_calculation_crisis_selfharm(self, mock_triage_engine):
        """Test triage tier 3 (crisis - self-harm ideation)"""
        from app.triage_engine import TriageTier
        
        tier = mock_triage_engine.calculate_tier(
            phq9_score=8,
            gad7_score=6,
            item9_selfharm=True
        )
        
        assert tier == TriageTier.TIER_3
    
    def test_full_triage_low_risk_pathway(self, mock_triage_engine):
        """Test complete low-risk triage pathway"""
        result = mock_triage_engine.perform_full_triage(
            phq2_q1=0,
            phq2_q2=1,
            phq9_responses={1: 1, 2: 1, 3: 1, 4: 0, 5: 0, 6: 0, 7: 0, 8: 0, 9: 0},
            gad7_responses={1: 0, 2: 0, 3: 0, 4: 0, 5: 0, 6: 0, 7: 0},
            item9_response=0
        )
        
        from app.triage_engine import TriageTier
        assert result.tier == TriageTier.TIER_1
        assert result.item9_selfharm is False
    
    def test_full_triage_crisis_pathway(self, mock_triage_engine):
        """Test complete crisis triage pathway"""
        result = mock_triage_engine.perform_full_triage(
            phq2_q1=3,
            phq2_q2=3,
            phq9_responses={1: 3, 2: 3, 3: 3, 4: 3, 5: 3, 6: 3, 7: 2, 8: 2, 9: 2},
            gad7_responses={1: 3, 2: 3, 3: 3, 4: 3, 5: 2, 6: 2, 7: 2},
            item9_response=2  # Active self-harm ideation
        )
        
        from app.triage_engine import TriageTier
        assert result.tier == TriageTier.TIER_3
        assert result.item9_selfharm is True
        assert result.safety_concern is True
        assert "IMMEDIATE CRISIS ESCALATION" in result.recommended_action

class TestPanicWipe:
    """Test panic-wipe security feature"""
    
    @pytest.mark.asyncio
    async def test_panic_wipe_code_9999(self, mock_session_manager):
        """Test panic-wipe triggered by code 9999"""
        session_id = "sess_12345"
        msisdn = "254712345678"
        
        # Create session
        await mock_session_manager.create_session(session_id, msisdn)
        
        # Verify session exists
        session = await mock_session_manager.get_session(session_id)
        assert session is not None
        
        # Trigger panic-wipe
        result = await mock_session_manager.wipe_session_data(msisdn)
        assert result is True
        
        # Verify session is gone
        wiped_session = await mock_session_manager.get_session(session_id)
        assert wiped_session is None

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
