from langchain_core.output_parsers import PydanticOutputParser
from typing import Dict, Any, List
import logging

from .llm_config import get_fast_llm
from ..prompts.prescription_summary_prompt import prescription_summary_prompt
from ..models.ai import PrescriptionSummary

logger = logging.getLogger(__name__)

# Create the parser
parser = PydanticOutputParser(pydantic_object=PrescriptionSummary)

# Build the chain: prompt | llm | parser
prescription_summary_chain = prescription_summary_prompt.partial(
    format_instructions=parser.get_format_instructions()
) | get_fast_llm() | parser


async def generate_prescription_summary(
    prescription_text: str,
    medications: List[Dict[str, Any]],
    patient_context: str = "none provided"
) -> PrescriptionSummary:
    """
    Generate a patient-friendly prescription summary.
    
    Args:
        prescription_text: Full prescription text from doctor
        medications: List of medication objects with name, dosage, frequency, duration
        patient_context: Patient age, conditions, etc.
        
    Returns:
        PrescriptionSummary with plain language explanation
    """
    try:
        logger.info(f"Generating prescription summary for {len(medications)} medications")
        
        # Format medications for the prompt
        medication_list = []
        for med in medications:
            med_str = f"- {med.get('name', 'Unknown')}: {med.get('dosage', '')} "
            med_str += f"{med.get('frequency', '')}, for {med.get('duration', '')}"
            medication_list.append(med_str)
        
        medications_text = "\n".join(medication_list)
        
        result = await prescription_summary_chain.ainvoke({
            "prescription_text": prescription_text,
            "medications": medications_text,
            "patient_context": patient_context
        })
        
        logger.info("Prescription summary generated successfully")
        return result
        
    except Exception as e:
        logger.error(f"prescription_summary_chain failed: {e}")
        
        # Graceful fallback
        fallback_instructions = []
        for med in medications:
            name = med.get('name', 'Unknown medication')
            dosage = med.get('dosage', '')
            frequency = med.get('frequency', '')
            duration = med.get('duration', '')
            
            instruction = f"Take {name}"
            if dosage:
                instruction += f" ({dosage})"
            if frequency:
                instruction += f" {frequency}"
            if duration:
                instruction += f" for {duration}"
            
            fallback_instructions.append(instruction)
        
        return PrescriptionSummary(
            plain_summary="Please follow the medication instructions provided by your doctor. "
                         "Contact your healthcare provider if you have any questions.",
            key_instructions=fallback_instructions,
            warnings=["Unable to check for drug interactions - please consult your pharmacist"],
            medication_schedule=[]
        )


def format_medication_schedule(medications: List[Dict[str, Any]]) -> List[str]:
    """
    Generate a simple medication schedule from prescription data.
    
    Args:
        medications: List of medication objects
        
    Returns:
        List of schedule strings
    """
    schedule = []
    
    for med in medications:
        name = med.get('name', 'Unknown')
        frequency = med.get('frequency', '').lower()
        
        if 'once daily' in frequency or '1 time' in frequency:
            schedule.append(f"{name}: Take once daily, preferably at the same time")
        elif 'twice daily' in frequency or '2 times' in frequency:
            schedule.append(f"{name}: Take twice daily (morning and evening)")
        elif 'three times' in frequency or '3 times' in frequency:
            schedule.append(f"{name}: Take three times daily (morning, afternoon, evening)")
        elif 'four times' in frequency or '4 times' in frequency:
            schedule.append(f"{name}: Take four times daily (every 6 hours)")
        elif 'as needed' in frequency or 'prn' in frequency.lower():
            schedule.append(f"{name}: Take as needed for symptoms")
        else:
            schedule.append(f"{name}: Follow doctor's instructions - {frequency}")
    
    return schedule


def validate_prescription_data(medications: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Validate prescription data before processing.
    
    Returns:
        Dict with 'valid' boolean and 'errors' list
    """
    errors = []
    
    if not medications or len(medications) == 0:
        errors.append("At least one medication must be provided")
    
    for i, med in enumerate(medications):
        if not med.get('name'):
            errors.append(f"Medication {i+1} is missing name")
        
        if not med.get('dosage'):
            errors.append(f"Medication {i+1} ({med.get('name', 'unknown')}) is missing dosage")
        
        if not med.get('frequency'):
            errors.append(f"Medication {i+1} ({med.get('name', 'unknown')}) is missing frequency")
    
    return {
        "valid": len(errors) == 0,
        "errors": errors
    }