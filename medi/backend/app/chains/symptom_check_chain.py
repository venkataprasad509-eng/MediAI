from langchain_core.output_parsers import PydanticOutputParser
from typing import Dict, Any
import logging

from .llm_config import get_reasoning_llm
from ..prompts.symptom_check_prompt import symptom_check_prompt
from ..models.ai import SymptomCheckResult

logger = logging.getLogger(__name__)

# Create the parser
parser = PydanticOutputParser(pydantic_object=SymptomCheckResult)

# Build the chain: prompt | llm | parser
symptom_check_chain = symptom_check_prompt.partial(
    format_instructions=parser.get_format_instructions()
) | get_reasoning_llm() | parser


async def run_symptom_check(
    symptoms: list[str], 
    duration: str, 
    severity: int,
    patient_context: str = "none provided",
    language: str = "English"
) -> SymptomCheckResult:
    """
    Run the symptom check chain with graceful fallback.
    
    Args:
        symptoms: List of symptoms reported by patient
        duration: How long symptoms have been present  
        severity: Self-reported severity (1-10)
        patient_context: Additional context about the patient
        language: Language for the AI response
        
    Returns:
        SymptomCheckResult with triage assessment
    """
    try:
        logger.info(f"Running symptom check for symptoms: {symptoms} in {language}")
        
        result = await symptom_check_chain.ainvoke({
            "symptoms": ", ".join(symptoms),
            "duration": duration,
            "severity": severity,
            "patient_context": patient_context,
            "language": language,
        })
        
        logger.info(f"Symptom check completed with urgency: {result.urgency}")
        return result
        
    except Exception as e:
        logger.error(f"symptom_check_chain failed: {e}")
        
        # Graceful fallback - never let the endpoint 500 on an LLM hiccup
        return SymptomCheckResult(
            urgency="medium",
            possible_conditions=[
                "Unable to assess due to technical issue",
                "Please consult with a healthcare provider"
            ],
            suggested_specialty="General Physician",
            follow_up_questions=[],
            disclaimer="We couldn't complete an AI assessment right now — please consult a "
                      "doctor directly, and use the Emergency button if symptoms are severe.",
            confidence_level="low"
        )


def validate_symptom_input(symptoms: list[str], duration: str, severity: int) -> Dict[str, Any]:
    """
    Validate symptom check input parameters.
    
    Returns:
        Dict with 'valid' boolean and 'errors' list
    """
    errors = []
    
    if not symptoms or len(symptoms) == 0:
        errors.append("At least one symptom must be provided")
    
    if len(symptoms) > 20:
        errors.append("Too many symptoms provided (max 20)")
    
    if not duration or len(duration.strip()) == 0:
        errors.append("Duration is required")
    
    if severity < 1 or severity > 10:
        errors.append("Severity must be between 1 and 10")
    
    # Check for potentially dangerous symptoms that should trigger emergency
    emergency_keywords = [
        "chest pain", "difficulty breathing", "severe headache", "stroke",
        "heart attack", "unconscious", "severe bleeding", "poisoning"
    ]
    
    has_emergency_symptom = any(
        any(keyword in symptom.lower() for keyword in emergency_keywords)
        for symptom in symptoms
    )
    
    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "has_emergency_symptom": has_emergency_symptom
    }