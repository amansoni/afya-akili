"""
Session State Machine - Redis-backed session management for USSD flow
Implements 15-minute TTL, PIN security, and session lifecycle
"""

import logging
import json
import uuid
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from argon2 import PasswordHasher
import redis.asyncio as redis

logger = logging.getLogger(__name__)

class SessionManager:
    """
    Manages USSD session state with Redis backend
    - TTL: 15 minutes per session
    - PIN: 4-digit Argon2id encrypted PIN for data access
    - Panic Wipe: Code 9999 securely erases all PII
    """
    
    SESSION_TTL = 15 * 60  # 15 minutes
    MAX_SESSION_ATTEMPTS = 3
    
    def __init__(self, redis_client: redis.Redis):
        self.redis_client = redis_client
        self.hasher = PasswordHasher()
        self.logger = logger
    
    async def create_session(self, session_id: str, msisdn: str) -> Dict[str, Any]:
        """Create new USSD session"""
        try:
            session = {
                "session_id": session_id,
                "msisdn_hash": self._hash_msisdn(msisdn),
                "msisdn_last4": msisdn[-4:],  # For panic-wipe verification
                "created_at": datetime.utcnow().isoformat(),
                "stage": "phq2_q1",
                "attempts": 0,
                "shared_phone": False,
                "responses": {}
            }
            
            # Store in Redis with TTL
            session_key = f"ussd:session:{session_id}"
            await self.redis_client.setex(
                session_key,
                self.SESSION_TTL,
                json.dumps(session)
            )
            
            # Create reverse index for MSISDN lookup (hashed, TTL 24h)
            msisdn_key = f"ussd:msisdn:{session['msisdn_hash']}"
            await self.redis_client.setex(
                msisdn_key,
                24 * 60 * 60,
                session_id
            )
            
            self.logger.info(f"✓ Session Created | SessionID: {session_id}")
            return session
            
        except Exception as e:
            self.logger.error(f"❌ Session Creation Failed: {e}")
            raise
    
    async def get_session(self, session_id: str, msisdn: str = None) -> Optional[Dict[str, Any]]:
        """Retrieve session from Redis"""
        try:
            session_key = f"ussd:session:{session_id}"
            session_data = await self.redis_client.get(session_key)
            
            if not session_data:
                return None
            
            session = json.loads(session_data)
            
            # Extend TTL on each access
            await self.redis_client.expire(session_key, self.SESSION_TTL)
            
            return session
            
        except Exception as e:
            self.logger.error(f"❌ Session Retrieval Failed: {e}")
            return None
    
    async def update_session(self, session_id: str, updates: Dict[str, Any]) -> bool:
        """Update session data"""
        try:
            session_key = f"ussd:session:{session_id}"
            session = await self.get_session(session_id)
            
            if not session:
                return False
            
            # Merge updates
            session.update(updates)
            session["updated_at"] = datetime.utcnow().isoformat()
            
            # Persist and extend TTL
            await self.redis_client.setex(
                session_key,
                self.SESSION_TTL,
                json.dumps(session)
            )
            
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Session Update Failed: {e}")
            return False
    
    async def store_response(
        self, 
        session_id: str, 
        question_id: str, 
        response: int
    ) -> bool:
        """Store user response in session"""
        try:
            session = await self.get_session(session_id)
            if not session:
                return False
            
            # Append to responses
            session["responses"][question_id] = {
                "value": response,
                "timestamp": datetime.utcnow().isoformat()
            }
            
            return await self.update_session(session_id, {"responses": session["responses"]})
            
        except Exception as e:
            self.logger.error(f"❌ Response Storage Failed: {e}")
            return False
    
    async def wipe_session_data(self, msisdn: str) -> bool:
        """
        Secure panic-wipe: Code 9999 erases all PII for given MSISDN
        
        Wipes:
        - All Redis session data
        - All stored responses
        - All cached identifiers
        """
        try:
            msisdn_hash = self._hash_msisdn(msisdn)
            msisdn_key = f"ussd:msisdn:{msisdn_hash}"
            
            # Find all sessions for this MSISDN
            session_id = await self.redis_client.get(msisdn_key)
            
            if session_id:
                session_key = f"ussd:session:{session_id}"
                await self.redis_client.delete(session_key)
                self.logger.warning(f"🧹 Panic-Wipe Completed | MSISDN Hash: {msisdn_hash[:16]}...")
            
            # Also wipe the reverse index
            await self.redis_client.delete(msisdn_key)
            
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Panic-Wipe Failed: {e}")
            return False
    
    def _hash_msisdn(self, msisdn: str) -> str:
        """Hash MSISDN using SHA-256 for privacy"""
        import hashlib
        # Remove formatting
        clean_msisdn = msisdn.replace("+", "").replace(" ", "")
        return hashlib.sha256(clean_msisdn.encode()).hexdigest()
    
    def encrypt_pin(self, pin: str) -> str:
        """Encrypt 4-digit PIN using Argon2id"""
        try:
            return self.hasher.hash(pin)
        except Exception as e:
            self.logger.error(f"PIN Encryption Failed: {e}")
            raise
    
    def verify_pin(self, pin: str, pin_hash: str) -> bool:
        """Verify 4-digit PIN against stored hash"""
        try:
            self.hasher.verify(pin_hash, pin)
            return True
        except:
            return False
