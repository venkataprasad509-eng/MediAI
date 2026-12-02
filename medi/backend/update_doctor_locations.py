import os
import sys
from dotenv import load_dotenv

env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
load_dotenv(env_path)

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.services.supabase_client import get_supabase

DOCTOR_LOCATIONS = [
    "Mumbai, Maharashtra",
    "Bengaluru, Karnataka",
    "Delhi, NCR",
    "Hyderabad, Telangana",
    "Chennai, Tamil Nadu",
    "Kolkata, West Bengal",
    "Pune, Maharashtra",
    "Ahmedabad, Gujarat",
    "Jaipur, Rajasthan",
    "Kochi, Kerala",
    "Chandigarh, Punjab",
    "Lucknow, Uttar Pradesh",
    "Indore, Madhya Pradesh",
    "Bhopal, Madhya Pradesh",
    "Coimbatore, Tamil Nadu",
]

def update_locations():
    supabase = get_supabase()
    print("Fetching doctors from database...")

    # Fetch all doctors
    res = supabase.table("doctor_profiles").select("id").execute()
    doctors = res.data or []
    print(f"Found {len(doctors)} doctor profile(s).")

    for i, doc in enumerate(doctors):
        loc = DOCTOR_LOCATIONS[i % len(DOCTOR_LOCATIONS)]
        try:
            supabase.table("doctor_profiles").update({"clinic_address": loc}).eq("id", doc["id"]).execute()
            print(f"Updated doctor [{doc['id']}] location to: {loc}")
        except Exception as e:
            print(f"Failed to update doctor {doc['id']}: {e}")

    print("Finished updating doctor locations!")

if __name__ == "__main__":
    update_locations()

