"""
FastAPI application entry point for USSD/SMS Gateway
Routes for USSD sessions, SMS callbacks, and health checks
"""

import logging
from fastapi import FastAPI, HTTPException, Request, BackgroundTasks
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import redis.asyncio as redis

from app.config import settings
from app.state_machine import SessionManager
from app.triage_engine import TriageEngine
from app.privacy_filter import PrivacyFilter

# Configure logging
logging.basicConfig(level=settings.LOG_LEVEL)
logger = logging.getLogger(__name__)

# Global state
session_manager = None
triage_engine = None
privacy_filter = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifecycle"""
    global session_manager, triage_engine, privacy_filter
    
    # Startup
    logger.info("🚀 Starting AfyaAkili USSD Gateway")
    redis_client = await redis.from_url(settings.REDIS_URL, decode_responses=True)
    session_manager = SessionManager(redis_client)
    triage_engine = TriageEngine()
    privacy_filter = PrivacyFilter()
    
    yield
    
    # Shutdown
    logger.info("🛑 Shutting down USSD Gateway")
    await redis_client.close()

app = FastAPI(
    title="AfyaAkili USSD Gateway",
    description="USSD/SMS interface for mental health screening in Sub-Saharan Africa",
    version="1.0.0",
    lifespan=lifespan
)

# ============================================================================
# Health & Status Endpoints
# ============================================================================

@app.get("/health", tags=["Health"])
async def health_check():
    """Service health check"""
    return {
        "status": "healthy",
        "service": "afya-akili-ussd-gateway",
        "version": "1.0.0",
        "redis_connected": session_manager is not None
    }

@app.get("/status", tags=["Health"])
async def status():
    """Detailed service status"""
    try:
        redis_info = await session_manager.redis_client.info()
        return {
            "status": "operational",
            "redis": {
                "connected_clients": redis_info.get("connected_clients"),
                "used_memory_mb": redis_info.get("used_memory") / (1024 * 1024)
            }
        }
    except Exception as e:
        logger.error(f"Status check failed: {e}")
        raise HTTPException(status_code=503, detail="Service unavailable")

# ============================================================================
# USSD Gateway Endpoints
# ============================================================================

@app.post("/ussd", tags=["USSD"])
async def handle_ussd(request: Request, background_tasks: BackgroundTasks):
    """
    USSD webhook endpoint for handling incoming USSD requests
    
    Request format (Safaricom/Airtel/Vodacom standard):
    {
        "sessionId": "unique-session-id",
        "phoneNumber": "+254712345678",
        "text": "current-menu-input",
        "serviceCode": "150",
        "networkCode": "12345"
    }
    """
    try:
        payload = await request.json()
        
        msisdn = payload.get("phoneNumber", "").replace("+", "")
        session_id = payload.get("sessionId")
        user_input = payload.get("text", "").strip()
        network_code = payload.get("networkCode")
        
        logger.info(f"📲 USSD Request | MSISDN: {msisdn[:6]}*** | SessionID: {session_id}")
        
        # Get or create session
        session = await session_manager.get_session(session_id, msisdn)
        
        if not session:
            # New session - start PHQ-2 screening
            session = await session_manager.create_session(session_id, msisdn)
            response_text = generate_phq2_start_menu()
        else:
            # Existing session - process input and generate next menu
            response_text = await process_ussd_input(session, user_input)
        
        # Update session with latest input
        await session_manager.update_session(session_id, {"last_input": user_input})
        
        # Privacy filter: sanitize responses for shared phone devices
        if session.get("shared_phone"):
            response_text = privacy_filter.sanitize_outbound(response_text)
        
        logger.info(f"✓ USSD Response | Chars: {len(response_text)} | Lines: {response_text.count(chr(10)) + 1}")
        
        return JSONResponse({
            "responseString": response_text
        })
        
    except Exception as e:
        logger.error(f"❌ USSD Error: {e}", exc_info=True)
        return JSONResponse({
            "responseString": "Service error. Please try again later."
        }, status_code=200)  # Return 200 to avoid MNO retry loops

@app.post("/sms/dlr", tags=["SMS"])
async def handle_sms_dlr(request: Request):
    """
    SMS Delivery Receipt webhook
    
    Request format:
    {
        "messageId": "msg-id-123",
        "phoneNumber": "+254712345678",
        "status": "delivered|failed|pending",
        "timestamp": "2024-01-15T14:30:00Z"
    }
    """
    try:
        payload = await request.json()
        
        message_id = payload.get("messageId")
        status = payload.get("status")
        
        logger.info(f"📬 SMS DLR | MessageID: {message_id} | Status: {status}")
        
        # Store DLR for audit trail
        await session_manager.redis_client.hset(
            f"sms:dlr:{message_id}",
            mapping=payload
        )
        
        return {"success": True}
        
    except Exception as e:
        logger.error(f"DLR Processing Error: {e}")
        return {"success": False, "error": str(e)}

@app.post("/sms/inbound", tags=["SMS"])
async def handle_sms_inbound(request: Request):
    """
    Inbound SMS webhook (for SMS-based panic wipe and direct messaging)
    
    Request format:
    {
        "phoneNumber": "+254712345678",
        "message": "9999",
        "timestamp": "2024-01-15T14:30:00Z"
    }
    """
    try:
        payload = await request.json()
        
        msisdn = payload.get("phoneNumber", "").replace("+", "")
        message = payload.get("message", "").strip()
        
        logger.info(f"📨 Inbound SMS | MSISDN: {msisdn[:6]}*** | Message: {message[:20]}")
        
        # Check for panic-wipe code (9999)
        if message == "9999":
            logger.warning(f"🚨 PANIC WIPE REQUESTED | MSISDN: {msisdn[:6]}***")
            await session_manager.wipe_session_data(msisdn)
            return {"success": True, "action": "panic_wipe"}
        
        return {"success": True}
        
    except Exception as e:
        logger.error(f"Inbound SMS Error: {e}")
        return {"success": False, "error": str(e)}

# ============================================================================
# Menu Generation Functions
# ============================================================================

def generate_phq2_start_menu() -> str:
    """Generate initial PHQ-2 screening menu"""
    return """AfyaAkili - Screening
━━━━━━━━━━━━━━━━━━━
Over the last 2 weeks:

1. Little interest in activities?
   0=Never
   1=Several days
   2=More than half
   3=Nearly every day
   
Reply: 0, 1, 2, or 3"""

def generate_crisis_escalation_menu(session: dict) -> str:
    """Generate crisis escalation protocol menu"""
    return """🚨 URGENT CRISIS DETECTED
━━━━━━━━━━━━━━━━━━━━━━━
Your responses indicate you may be at risk.

1=I need help now
2=I will contact facility
3=Cancel/Exit

Please reply: 1, 2, or 3"""

async def process_ussd_input(session: dict, user_input: str) -> str:
    """Process user input and generate appropriate response menu"""
    
    # In a real implementation, this would:
    # 1. Parse user input
    # 2. Store responses in session
    # 3. Apply triage rules (PHQ-2 -> PHQ-9, Item 9 detection)
    # 4. Generate next menu or trigger escalation
    
    if not user_input:
        return "Invalid input. Please reply with a number."
    
    stage = session.get("stage", "phq2_q1")
    
    # Mock response - actual implementation would have full state machine
    return f"Response noted. Next question coming..."
