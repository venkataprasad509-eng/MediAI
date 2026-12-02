import asyncio
import random
from datetime import datetime, timedelta
import uuid

# Set up environment for testing
import sys
import os
from dotenv import load_dotenv

env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
load_dotenv(env_path)

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.services.supabase_client import get_supabase
from supabase import Client

def seed_database():
    print("Starting database seed...")
    supabase: Client = get_supabase()

    # --- 1. Doctors ---
    doctor_specialties = ["General Physician", "Cardiologist", "Dermatologist", "Pediatrician", "Gynecologist", "Orthopedic", "Psychiatrist", "ENT", "Neurologist", "Dentist"]
    doctor_locations = [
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
    doctors_data = []

    first_names = ['Rajesh', 'Priya', 'Amit', 'Neha', 'Sanjay', 'Anjali', 'Vikram', 'Pooja', 'Karan', 'Sneha', 'Rohan', 'Kavita', 'Arjun', 'Divya', 'Siddharth']
    last_names = ['Kumar', 'Singh', 'Sharma', 'Patel', 'Gupta', 'Verma', 'Reddy', 'Nair', 'Rao', 'Das', 'Mehta', 'Joshi', 'Malhotra', 'Iyer', 'Kapoor']

    for i in range(15):
        email = f"doctor{i}@example.com"
        name = f"Dr. {first_names[i % len(first_names)]} {last_names[i % len(last_names)]}"
        specialty = doctor_specialties[i % len(doctor_specialties)]
        location = doctor_locations[i % len(doctor_locations)]
        
        # Check if user exists
        try:
            # We will use signup, but admin.create_user is better
            resp = supabase.auth.admin.create_user({
                "email": email,
                "password": "Password123!",
                "email_confirm": True,
                "user_metadata": {"full_name": name, "role": "doctor"}
            })
            user_id = resp.user.id
            print(f"Created doctor: {name}")
            
            # Insert profile
            supabase.table("profiles").insert({
                "id": user_id,
                "email": email,
                "role": "doctor",
                "full_name": name,
                "is_verified": i < 12 # First 12 verified
            }).execute()

            # Insert doctor profile
            supabase.table("doctor_profiles").insert({
                "id": user_id,
                "specialization": specialty,
                "license_number": f"LIC-{random.randint(10000, 99999)}-{i}",
                "experience_years": random.randint(2, 25),
                "consultation_fee": random.randint(300, 1500),
                "bio": f"Experienced {specialty} with a focus on patient care. Dedicated to providing the best medical advice.",
                "clinic_address": location,
                "clinic_phone": f"+91-{random.randint(9000000000, 9999999999)}",
                "is_available": True,
                "average_rating": round(random.uniform(3.8, 5.0), 1),
                "total_reviews": random.randint(5, 50)
            }).execute()
            
            doctors_data.append(user_id)
            
            # Insert availability slots
            for day_offset in range(7):
                date_str = (datetime.now() + timedelta(days=day_offset)).strftime("%Y-%m-%d")
                for hour in [10, 11, 14, 15, 16]:
                    time_slot = f"{hour:02d}:00"
                    is_avail = random.random() > 0.3
                    supabase.table("doctor_availability").insert({
                        "doctor_id": user_id,
                        "available_date": date_str,
                        "time_slot": time_slot,
                        "is_available": is_avail
                    }).execute()
        except Exception as e:
            print(f"Doctor {email} already exists or encountered error: {e}")
            try:
                prof = supabase.table("profiles").select("id").eq("email", email).execute()
                if prof.data:
                    u_id = prof.data[0]["id"]
                    supabase.table("doctor_profiles").update({"clinic_address": location}).eq("id", u_id).execute()
                    print(f"Updated location for {email} to {location}")
                    doctors_data.append(u_id)
            except Exception as upd_err:
                print(f"Could not update location for {email}: {upd_err}")

    # --- 2. Patients ---
    patients_data = []
    for i in range(5):
        email = f"patient{i}@example.com"
        name = f"Patient {['A', 'B', 'C', 'D', 'E'][i]}"
        try:
            resp = supabase.auth.admin.create_user({
                "email": email,
                "password": "Password123!",
                "email_confirm": True,
                "user_metadata": {"full_name": name, "role": "patient"}
            })
            user_id = resp.user.id
            print(f"Created patient: {name}")
            
            # Insert profile
            supabase.table("profiles").insert({
                "id": user_id,
                "email": email,
                "role": "patient",
                "full_name": name,
                "is_verified": True
            }).execute()

            # Insert patient profile
            supabase.table("patient_profiles").insert({
                "id": user_id,
                "date_of_birth": "1990-01-01",
                "blood_type": random.choice(["A+", "O+", "B+", "AB+"])
            }).execute()
            
            patients_data.append(user_id)
        except Exception as e:
            print(f"Error creating patient {email}: {e}")

    # --- 3. Medicines ---
    categories = ["Pain Relief", "Fever", "Diabetes", "Cardiac", "Antibiotic", "Skincare", "Vitamins", "Digestive"]
    for i in range(40):
        cat = categories[i % len(categories)]
        med_name = f"Med_{cat}_{i}"
        try:
            supabase.table("medicines").insert({
                "name": med_name,
                "quantity_available": random.choice([0, 5, 50, 100, 200]),
                "price": random.randint(20, 800),
                "requires_prescription": cat in ["Antibiotic", "Cardiac", "Diabetes"],
                "category": cat
            }).execute()
        except Exception as e:
            pass # ignore conflicts

    # --- 4. Appointments ---
    if doctors_data and patients_data:
        for i in range(10):
            patient_id = random.choice(patients_data)
            doctor_id = random.choice(doctors_data)
            date_str = (datetime.now() - timedelta(days=random.randint(1, 30))).strftime("%Y-%m-%d")
            try:
                supabase.table("appointments").insert({
                    "patient_id": patient_id,
                    "doctor_id": doctor_id,
                    "appointment_date": date_str,
                    "time_slot": "10:00",
                    "status": "completed",
                    "reason": "Regular checkup",
                    "consultation_type": "video"
                }).execute()
            except Exception as e:
                print(f"Error creating appointment: {e}")

    print("Seeding complete.")

if __name__ == "__main__":
    seed_database()
