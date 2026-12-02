from langchain_core.output_parsers import PydanticOutputParser
from typing import Dict, Any, List, Optional
import logging
from datetime import datetime, timedelta

from .llm_config import get_reasoning_llm
from ..prompts.follow_up_prompt import follow_up_prompt
from ..models.ai import SymptomCheckResult, ConversationSession

logger = logging.getLogger(__name__)

# In-memory session store for MVP (use Redis in production)
conversation_sessions: Dict[str, ConversationSession] = {}

# Create the parser
parser = PydanticOutputParser(pydantic_object=SymptomCheckResult)

# Build the chain: prompt | llm | parser
follow_up_chain = follow_up_prompt.partial(
    format_instructions=parser.get_format_instructions()
) | get_reasoning_llm() | parser


def create_session(session_id: str, initial_symptoms: Dict[str, Any]) -> ConversationSession:
    """Create a new conversation session."""
    session = ConversationSession(
        session_id=session_id,
        messages=[{
            "type": "initial_symptoms",
            "content": initial_symptoms,
            "timestamp": datetime.utcnow().isoformat()
        }],
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
        status="active"
    )
    
    conversation_sessions[session_id] = session
    return session


def get_session(session_id: str) -> Optional[ConversationSession]:
    """Get existing conversation session."""
    session = conversation_sessions.get(session_id)
    
    # Check if session is expired (1 hour timeout)
    if session and datetime.utcnow() - session.updated_at > timedelta(hours=1):
        session.status = "expired"
        return None
    
    return session


def add_to_session(session_id: str, message_type: str, content: Any) -> None:
    """Add a message to the conversation session."""
    session = conversation_sessions.get(session_id)
    if session:
        session.messages.append({
            "type": message_type,
            "content": content,
            "timestamp": datetime.utcnow().isoformat()
        })
        session.updated_at = datetime.utcnow()


def format_conversation_history(session: ConversationSession) -> str:
    """Format conversation history for the LLM prompt."""
    history_parts = []
    
    for message in session.messages:
        if message["type"] == "initial_symptoms":
            content = message["content"]
            history_parts.append(f"Initial symptoms: {content.get('symptoms', [])}")
            history_parts.append(f"Duration: {content.get('duration', 'unknown')}")
            history_parts.append(f"Severity: {content.get('severity', 'unknown')}/10")
        
        elif message["type"] == "follow_up_questions":
            questions = message["content"]
            history_parts.append(f"Follow-up questions asked: {questions}")
        
        elif message["type"] == "follow_up_answers":
            answers = message["content"]
            history_parts.append(f"Patient answers: {answers}")
        
        elif message["type"] == "assessment":
            assessment = message["content"]
            history_parts.append(f"Previous assessment: {assessment.get('urgency', 'unknown')} urgency")
    
    return "\n".join(history_parts)


async def run_follow_up_assessment(
    session_id: str,
    follow_up_answers: List[str]
) -> SymptomCheckResult:
    """
    Run follow-up assessment based on conversation history.
    
    Args:
        session_id: Session ID for the conversation
        follow_up_answers: Patient's answers to follow-up questions
        
    Returns:
        Updated SymptomCheckResult
    """
    try:
        session = get_session(session_id)
        if not session:
            logger.warning(f"Session {session_id} not found or expired")
            return SymptomCheckResult(
                urgency="medium",
                possible_conditions=["Session expired - please start over"],
                suggested_specialty="General Physician",
                follow_up_questions=[],
                disclaimer="Your session has expired. Please start a new symptom check.",
                confidence_level="low"
            )
        
        # Add follow-up answers to session
        add_to_session(session_id, "follow_up_answers", follow_up_answers)
        
        # Format conversation history
        conversation_history = format_conversation_history(session)
        
        logger.info(f"Running follow-up assessment for session: {session_id}")
        
        result = await follow_up_chain.ainvoke({
            "conversation_history": conversation_history,
            "follow_up_answers": "\n".join(follow_up_answers)
        })
        
        # Add assessment to session
        add_to_session(session_id, "assessment", {
            "urgency": result.urgency,
            "possible_conditions": result.possible_conditions,
            "suggested_specialty": result.suggested_specialty
        })
        
        # Check if we should stop asking follow-up questions
        rounds_count = sum(1 for msg in session.messages if msg["type"] == "follow_up_questions")
        
        if rounds_count >= 3 or result.urgency in ["high", "emergency"]:
            # Stop follow-up rounds
            result.follow_up_questions = []
            session.status = "completed"
        elif result.follow_up_questions:
            # Add new follow-up questions to session
            add_to_session(session_id, "follow_up_questions", result.follow_up_questions)
        
        logger.info(f"Follow-up assessment completed with urgency: {result.urgency}")
        return result
        
    except Exception as e:
        logger.error(f"follow_up_chain failed: {e}")
        
        # Graceful fallback
        return SymptomCheckResult(
            urgency="medium",
            possible_conditions=[
                "Unable to complete follow-up assessment",
                "Please consult with a healthcare provider"
            ],
            suggested_specialty="General Physician",
            follow_up_questions=[],
            disclaimer="We couldn't complete the follow-up assessment. Please consult a "
                      "doctor directly, and use the Emergency button if symptoms are severe.",
            confidence_level="low"
        )


def cleanup_expired_sessions():
    """Clean up expired conversation sessions."""
    current_time = datetime.utcnow()
    expired_sessions = [
        session_id for session_id, session in conversation_sessions.items()
        if current_time - session.updated_at > timedelta(hours=1)
    ]
    
    for session_id in expired_sessions:
        del conversation_sessions[session_id]
    
    if expired_sessions:
        logger.info(f"Cleaned up {len(expired_sessions)} expired conversation sessions")