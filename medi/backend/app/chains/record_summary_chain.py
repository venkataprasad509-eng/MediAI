from langchain_core.output_parsers import PydanticOutputParser
from typing import Dict, Any
import logging
from datetime import datetime

from .llm_config import get_fast_llm
from ..prompts.record_summary_prompt import record_summary_prompt
from ..models.ai import RecordSummary

logger = logging.getLogger(__name__)

# Create the parser
parser = PydanticOutputParser(pydantic_object=RecordSummary)

# Build the chain: prompt | llm | parser
record_summary_chain = record_summary_prompt.partial(
    format_instructions=parser.get_format_instructions()
) | get_fast_llm() | parser


async def generate_record_summary(
    record_content: str,
    visit_type: str = "consultation",
    doctor_name: str = "Healthcare Provider",
    visit_date: str = None
) -> RecordSummary:
    """
    Generate a patient-friendly summary of a medical record or visit.
    
    Args:
        record_content: Full content of the medical record/visit notes
        visit_type: Type of visit (consultation, follow-up, emergency, etc.)
        doctor_name: Name of the healthcare provider
        visit_date: Date of the visit
        
    Returns:
        RecordSummary with structured summary information
    """
    try:
        logger.info(f"Generating record summary for {visit_type} visit")
        
        if visit_date is None:
            visit_date = datetime.now().strftime("%Y-%m-%d")
        
        result = await record_summary_chain.ainvoke({
            "record_content": record_content,
            "visit_type": visit_type,
            "doctor_name": doctor_name,
            "visit_date": visit_date
        })
        
        logger.info("Record summary generated successfully")
        return result
        
    except Exception as e:
        logger.error(f"record_summary_chain failed: {e}")
        
        # Graceful fallback
        return RecordSummary(
            summary=f"Medical {visit_type} with {doctor_name} on {visit_date}. "
                   "Unable to generate detailed summary - please refer to original record.",
            key_findings=["Summary generation unavailable"],
            follow_up_instructions=["Please contact your healthcare provider for details"],
            medications_prescribed=[]
        )


def extract_key_sections(record_content: str) -> Dict[str, str]:
    """
    Extract key sections from medical record text.
    
    Args:
        record_content: Raw medical record text
        
    Returns:
        Dict with extracted sections
    """
    sections = {
        "chief_complaint": "",
        "assessment": "",
        "plan": "",
        "medications": "",
        "follow_up": ""
    }
    
    content_lower = record_content.lower()
    
    # Simple keyword-based section extraction
    if "chief complaint" in content_lower or "cc:" in content_lower:
        # Extract chief complaint section
        pass
    
    if "assessment" in content_lower or "diagnosis" in content_lower:
        # Extract assessment/diagnosis section
        pass
    
    if "plan" in content_lower or "treatment" in content_lower:
        # Extract treatment plan section
        pass
    
    if "medications" in content_lower or "prescriptions" in content_lower:
        # Extract medication section
        pass
    
    if "follow up" in content_lower or "next visit" in content_lower:
        # Extract follow-up instructions
        pass
    
    return sections


def validate_record_data(record_content: str, visit_type: str) -> Dict[str, Any]:
    """
    Validate record data before processing.
    
    Returns:
        Dict with 'valid' boolean and 'errors' list
    """
    errors = []
    
    if not record_content or len(record_content.strip()) == 0:
        errors.append("Record content cannot be empty")
    
    if len(record_content) > 10000:  # Reasonable limit for record size
        errors.append("Record content is too long (max 10,000 characters)")
    
    valid_visit_types = [
        "consultation", "follow-up", "emergency", "routine", "specialist",
        "telemedicine", "in-person", "procedure", "lab-review"
    ]
    
    if visit_type not in valid_visit_types:
        errors.append(f"Invalid visit type. Must be one of: {', '.join(valid_visit_types)}")
    
    return {
        "valid": len(errors) == 0,
        "errors": errors
    }


async def batch_generate_summaries(
    records: List[Dict[str, Any]]
) -> List[RecordSummary]:
    """
    Generate summaries for multiple records in batch.
    
    Args:
        records: List of record dictionaries with content, visit_type, etc.
        
    Returns:
        List of RecordSummary objects
    """
    summaries = []
    
    for record in records:
        try:
            summary = await generate_record_summary(
                record_content=record.get("content", ""),
                visit_type=record.get("visit_type", "consultation"),
                doctor_name=record.get("doctor_name", "Healthcare Provider"),
                visit_date=record.get("visit_date")
            )
            summaries.append(summary)
        except Exception as e:
            logger.error(f"Failed to generate summary for record: {e}")
            # Add fallback summary for failed record
            summaries.append(RecordSummary(
                summary="Unable to generate summary for this record",
                key_findings=[],
                follow_up_instructions=[],
                medications_prescribed=[]
            ))
    
    return summaries