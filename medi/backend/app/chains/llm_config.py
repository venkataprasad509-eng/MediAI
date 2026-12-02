from langchain_groq import ChatGroq
from ..config import settings
import logging

logger = logging.getLogger(__name__)

# Reasoning-heavy: symptom triage, prescription/record summaries
llm_reasoning = ChatGroq(
    api_key=settings.groq_api_key,
    model="openai/gpt-oss-120b",
    temperature=0.2,
    max_retries=2,
    timeout=15,
)

# Fast/cheap: follow-up question generation, quick classification
llm_fast = ChatGroq(
    api_key=settings.groq_api_key,
    model="openai/gpt-oss-20b", 
    temperature=0.3,
    max_retries=2,
    timeout=10,
)

def get_reasoning_llm() -> ChatGroq:
    """Get the reasoning LLM instance for complex medical tasks."""
    return llm_reasoning

def get_fast_llm() -> ChatGroq:
    """Get the fast LLM instance for quick tasks."""
    return llm_fast