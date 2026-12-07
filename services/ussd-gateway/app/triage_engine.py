"""
Triage Engine - Stepped mental health assessment algorithm
PHQ-2 -> PHQ-9, Item 9 self-harm detection, tier 1/2/3 routing
"""

import logging
from typing import Dict, List, Tuple
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)

class TriageTier(Enum):
    """Mental health triage severity levels"""
    TIER_1 = 1  # Low risk - routine care
    TIER_2 = 2  # Moderate risk - primary care plus counseling
    TIER_3 = 3  # High/Crisis - urgent specialist referral

@dataclass
class TriageResult:
    """Result of triage assessment"""
    tier: TriageTier
    phq9_score: int
    gad7_score: int
    item9_selfharm: bool
    requires_escalation: bool
    recommended_action: str
    safety_concern: bool

class TriageEngine:
    """
    Implements mhGAP stepped mental health triage
    Uses PHQ-2/PHQ-9 for depression screening
    Uses Item 9 for self-harm/suicidal ideation detection
    """
    
    # PHQ-2 Thresholds
    PHQ2_THRESHOLD = 3  # Score ≥3 warrants full PHQ-9
    
    # PHQ-9 Severity Thresholds
    PHQ9_MINIMAL = 5
    PHQ9_MILD = 10
    PHQ9_MODERATE = 15
    PHQ9_SEVERE = 20
    
    # GAD-7 Severity Thresholds
    GAD7_MINIMAL = 5
    GAD7_MILD = 10
    GAD7_MODERATE = 15
    GAD7_SEVERE = 20
    
    # Item 9 Self-harm Detection (critical)
    ITEM9_THRESHOLD = 1  # Any score ≥1 is high risk
    
    def __init__(self):
        self.logger = logger
    
    def triage_phq2(self, q1: int, q2: int) -> Tuple[int, bool]:
        """
        Assess initial PHQ-2 (2-item depression screening)
        Q1: Little interest or pleasure in activities (0-3)
        Q2: Feeling down, depressed, or hopeless (0-3)
        
        Returns:
            (phq2_score, should_proceed_to_phq9)
        """
        phq2_score = q1 + q2
        proceed_to_full = phq2_score >= self.PHQ2_THRESHOLD
        
        self.logger.info(f"PHQ-2 Screening | Score: {phq2_score}/6 | Full Assessment: {proceed_to_full}")
        
        return phq2_score, proceed_to_full
    
    def triage_phq9(self, responses: Dict[int, int]) -> Tuple[int, str]:
        """
        Assess full PHQ-9 (9-item depression severity scale)
        
        Args:
            responses: Dict of question (1-9) to response (0-3)
        
        Returns:
            (phq9_score, severity_level)
        """
        phq9_score = sum(responses.values())
        
        if phq9_score < self.PHQ9_MINIMAL:
            severity = "none"
        elif phq9_score < self.PHQ9_MILD:
            severity = "minimal"
        elif phq9_score < self.PHQ9_MODERATE:
            severity = "mild"
        elif phq9_score < self.PHQ9_SEVERE:
            severity = "moderate"
        else:
            severity = "severe"
        
        self.logger.info(f"PHQ-9 Assessment | Score: {phq9_score}/27 | Severity: {severity}")
        
        return phq9_score, severity
    
    def triage_gad7(self, responses: Dict[int, int]) -> Tuple[int, str]:
        """
        Assess GAD-7 (7-item anxiety severity scale)
        Parallel assessment to PHQ-9
        
        Args:
            responses: Dict of question (1-7) to response (0-3)
        
        Returns:
            (gad7_score, severity_level)
        """
        gad7_score = sum(responses.values())
        
        if gad7_score < self.GAD7_MINIMAL:
            severity = "none"
        elif gad7_score < self.GAD7_MILD:
            severity = "minimal"
        elif gad7_score < self.GAD7_MODERATE:
            severity = "mild"
        elif gad7_score < self.GAD7_SEVERE:
            severity = "moderate"
        else:
            severity = "severe"
        
        self.logger.info(f"GAD-7 Assessment | Score: {gad7_score}/21 | Severity: {severity}")
        
        return gad7_score, severity
    
    def detect_selfharm_risk(self, item9_response: int) -> Tuple[bool, str]:
        """
        CRITICAL: Detect self-harm/suicidal ideation risk
        
        PHQ-9 Item 9: "Thoughts that you would be better off dead or of 
        hurting yourself in some way"
        
        0 = Not at all
        1 = Several days
        2 = More than half the days
        3 = Nearly every day
        
        Any response >0 requires immediate crisis escalation
        
        Args:
            item9_response: Response value (0-3)
        
        Returns:
            (is_high_risk, risk_description)
        """
        if item9_response < self.ITEM9_THRESHOLD:
            return False, "No self-harm risk detected"
        
        risk_descriptions = {
            1: "🚨 Passive self-harm ideation detected",
            2: "🚨 ACTIVE self-harm ideation detected",
            3: "🚨 SEVERE self-harm ideation - IMMEDIATE CRISIS ESCALATION REQUIRED"
        }
        
        self.logger.warning(f"🚨 SELF-HARM RISK DETECTED | Item 9: {item9_response}/3 | {risk_descriptions[item9_response]}")
        
        return True, risk_descriptions.get(item9_response, "Unknown risk level")
    
    def calculate_tier(
        self, 
        phq9_score: int, 
        gad7_score: int, 
        item9_selfharm: bool
    ) -> TriageTier:
        """
        Calculate overall triage tier (1-3)
        
        TIER 1 (Low Risk):
        - PHQ-9 < 10 AND GAD-7 < 10
        - No self-harm ideation
        
        TIER 2 (Moderate Risk):
        - PHQ-9 10-19 OR GAD-7 10-19
        - Requires PHC/counseling referral
        
        TIER 3 (High/Crisis):
        - PHQ-9 ≥ 20 OR GAD-7 ≥ 20
        - Item 9 ≥ 1 (self-harm ideation)
        - Requires immediate psychiatric hub/emergency referral
        """
        if item9_selfharm:
            return TriageTier.TIER_3
        
        if phq9_score >= 20 or gad7_score >= 20:
            return TriageTier.TIER_3
        
        if phq9_score >= 10 or gad7_score >= 10:
            return TriageTier.TIER_2
        
        return TriageTier.TIER_1
    
    def perform_full_triage(
        self,
        phq2_q1: int,
        phq2_q2: int,
        phq9_responses: Dict[int, int] = None,
        gad7_responses: Dict[int, int] = None,
        item9_response: int = 0
    ) -> TriageResult:
        """
        Perform complete stepped triage assessment
        
        Returns:
            TriageResult with comprehensive assessment
        """
        # PHQ-2 screening
        phq2_score, proceed_phq9 = self.triage_phq2(phq2_q1, phq2_q2)
        
        # Full PHQ-9 (if indicated)
        phq9_score = 0
        phq9_severity = "none"
        if proceed_phq9 and phq9_responses:
            phq9_score, phq9_severity = self.triage_phq9(phq9_responses)
        
        # GAD-7 anxiety assessment
        gad7_score = 0
        gad7_severity = "none"
        if gad7_responses:
            gad7_score, gad7_severity = self.triage_gad7(gad7_responses)
        
        # Self-harm risk detection (CRITICAL)
        item9_risk, risk_msg = self.detect_selfharm_risk(item9_response)
        
        # Calculate tier
        tier = self.calculate_tier(phq9_score, gad7_score, item9_risk)
        
        # Determine recommended action
        if tier == TriageTier.TIER_3:
            if item9_risk:
                action = "🚨 IMMEDIATE CRISIS ESCALATION - Voice callback + 5-min supervisor alert"
            else:
                action = "URGENT: Refer to psychiatric hub within 24 hours"
        elif tier == TriageTier.TIER_2:
            action = "REFER: Schedule PHC/counseling within 7 days"
        else:
            action = "ROUTINE: Provide psychoeducation, 1-month follow-up"
        
        return TriageResult(
            tier=tier,
            phq9_score=phq9_score,
            gad7_score=gad7_score,
            item9_selfharm=item9_risk,
            requires_escalation=tier in [TriageTier.TIER_2, TriageTier.TIER_3],
            recommended_action=action,
            safety_concern=item9_risk
        )
