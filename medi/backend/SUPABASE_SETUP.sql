-- MediConnect Database Setup Script
-- Run this in Supabase SQL Editor: https://supabase.com/dashboard/project/_/sql

-- ==========================================
-- 1. CREATE PROFILES TABLE
-- ==========================================
CREATE TABLE IF NOT EXISTS profiles (
    id UUID REFERENCES auth.users(id) ON DELETE CASCADE PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('patient', 'doctor', 'admin', 'delivery_partner')),
    full_name TEXT NOT NULL,
    phone TEXT,
    avatar_url TEXT,
    is_verified BOOLEAN DEFAULT FALSE,
    profile_data JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_profiles_role ON profiles(role);
CREATE INDEX IF NOT EXISTS idx_profiles_email ON profiles(email);
CREATE INDEX IF NOT EXISTS idx_profiles_is_verified ON profiles(is_verified);

-- ==========================================
-- 2. CREATE PATIENT PROFILES TABLE
-- ==========================================
CREATE TABLE IF NOT EXISTS patient_profiles (
    id UUID REFERENCES auth.users(id) ON DELETE CASCADE PRIMARY KEY,
    date_of_birth DATE,
    blood_type TEXT,
    emergency_contact TEXT,
    emergency_contact_phone TEXT,
    allergies TEXT[] DEFAULT '{}',
    medical_history JSONB DEFAULT '{}',
    insurance_provider TEXT,
    insurance_id TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- ==========================================
-- 3. CREATE DOCTOR PROFILES TABLE
-- ==========================================
CREATE TABLE IF NOT EXISTS doctor_profiles (
    id UUID REFERENCES auth.users(id) ON DELETE CASCADE PRIMARY KEY,
    specialization TEXT NOT NULL,
    license_number TEXT UNIQUE NOT NULL,
    experience_years INTEGER,
    consultation_fee DECIMAL(10, 2) NOT NULL,
    bio TEXT,
    qualifications TEXT[] DEFAULT '{}',
    clinic_address TEXT,
    clinic_phone TEXT,
    is_available BOOLEAN DEFAULT TRUE,
    verification_status TEXT NOT NULL DEFAULT 'verified' CHECK (verification_status IN ('pending', 'verified', 'rejected')),
    average_rating DECIMAL(3, 2) DEFAULT 0,
    total_reviews INTEGER DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_doctor_specialization ON doctor_profiles(specialization);
CREATE INDEX IF NOT EXISTS idx_doctor_license ON doctor_profiles(license_number);

-- ==========================================
-- 4. CREATE DOCTOR AVAILABILITY TABLE
-- ==========================================
CREATE TABLE IF NOT EXISTS doctor_availability (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    doctor_id UUID REFERENCES doctor_profiles(id) ON DELETE CASCADE NOT NULL,
    available_date DATE NOT NULL,
    time_slot TEXT NOT NULL CHECK (time_slot ~ '^\d{2}:\d{2}$'),
    is_available BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(doctor_id, available_date, time_slot)
);

CREATE INDEX IF NOT EXISTS idx_doctor_availability_date ON doctor_availability(available_date);
CREATE INDEX IF NOT EXISTS idx_doctor_availability_doctor ON doctor_availability(doctor_id);

-- ==========================================
-- 5. CREATE APPOINTMENTS TABLE
-- ==========================================
CREATE TABLE IF NOT EXISTS appointments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID REFERENCES patient_profiles(id) ON DELETE CASCADE NOT NULL,
    doctor_id UUID REFERENCES doctor_profiles(id) NOT NULL,
    appointment_date DATE NOT NULL,
    time_slot TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'scheduled' CHECK (status IN ('scheduled', 'completed', 'cancelled', 'no_show')),
    reason TEXT,
    notes TEXT,
    consultation_type TEXT DEFAULT 'video' CHECK (consultation_type IN ('video', 'audio', 'in-person')),
    meeting_url TEXT,
    prescriptions_id UUID,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_appointments_patient ON appointments(patient_id);
CREATE INDEX IF NOT EXISTS idx_appointments_doctor ON appointments(doctor_id);
CREATE INDEX IF NOT EXISTS idx_appointments_date ON appointments(appointment_date);
CREATE INDEX IF NOT EXISTS idx_appointments_status ON appointments(status);

-- ==========================================
-- 6. CREATE MEDICINES TABLE
-- ==========================================
CREATE TABLE IF NOT EXISTS medicines (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT UNIQUE NOT NULL,
    description TEXT,
    quantity_available INTEGER NOT NULL DEFAULT 0,
    price DECIMAL(10, 2) NOT NULL,
    manufacturer TEXT,
    expiry_date DATE,
    requires_prescription BOOLEAN DEFAULT FALSE,
    category TEXT,
    sku TEXT UNIQUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_medicines_name ON medicines(name);
CREATE INDEX IF NOT EXISTS idx_medicines_category ON medicines(category);

-- ==========================================
-- 7. CREATE ORDERS TABLE
-- ==========================================
CREATE TABLE IF NOT EXISTS orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID REFERENCES patient_profiles(id) ON DELETE CASCADE NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'confirmed', 'shipped', 'delivered', 'cancelled')),
    delivery_address TEXT NOT NULL,
    delivery_phone TEXT,
    delivery_date DATE,
    notes TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_orders_patient ON orders(patient_id);
CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);

-- ==========================================
-- 8. CREATE PRESCRIPTIONS TABLE
-- ==========================================
CREATE TABLE IF NOT EXISTS prescriptions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    appointment_id UUID REFERENCES appointments(id) ON DELETE CASCADE,
    doctor_id UUID REFERENCES doctor_profiles(id) NOT NULL,
    patient_id UUID REFERENCES patient_profiles(id) ON DELETE CASCADE NOT NULL,
    medications JSONB NOT NULL,
    diagnosis TEXT,
    instructions TEXT,
    notes TEXT,
    status TEXT DEFAULT 'active' CHECK (status IN ('active', 'cancelled', 'completed')),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_prescriptions_patient ON prescriptions(patient_id);
CREATE INDEX IF NOT EXISTS idx_prescriptions_doctor ON prescriptions(doctor_id);
CREATE INDEX IF NOT EXISTS idx_prescriptions_appointment ON prescriptions(appointment_id);

-- ==========================================
-- 9. CREATE EMERGENCY TABLES
-- ==========================================
CREATE TABLE IF NOT EXISTS emergency_incidents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID REFERENCES patient_profiles(id) ON DELETE CASCADE,
    location POINT NOT NULL,
    description TEXT NOT NULL,
    severity TEXT NOT NULL CHECK (severity IN ('low', 'medium', 'high', 'critical')),
    status TEXT DEFAULT 'active' CHECK (status IN ('active', 'resolved', 'cancelled')),
    emergency_contact TEXT,
    emergency_contact_phone TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_emergency_incidents_status ON emergency_incidents(status);
CREATE INDEX IF NOT EXISTS idx_emergency_incidents_severity ON emergency_incidents(severity);

CREATE TABLE IF NOT EXISTS ambulances (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vehicle_number TEXT UNIQUE NOT NULL,
    driver_name TEXT NOT NULL,
    driver_phone TEXT NOT NULL,
    current_location POINT,
    status TEXT DEFAULT 'available' CHECK (status IN ('available', 'on_duty', 'maintenance')),
    equipment_type TEXT[] DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_ambulances_status ON ambulances(status);

CREATE TABLE IF NOT EXISTS ambulance_dispatches (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    incident_id UUID REFERENCES emergency_incidents(id) ON DELETE CASCADE NOT NULL,
    ambulance_id UUID REFERENCES ambulances(id) NOT NULL,
    dispatch_time TIMESTAMPTZ DEFAULT NOW(),
    arrival_time TIMESTAMPTZ,
    completion_time TIMESTAMPTZ,
    status TEXT DEFAULT 'dispatched' CHECK (status IN ('dispatched', 'arrived', 'completed')),
    eta_minutes INTEGER,
    notes TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_dispatches_incident ON ambulance_dispatches(incident_id);
CREATE INDEX IF NOT EXISTS idx_dispatches_ambulance ON ambulance_dispatches(ambulance_id);

CREATE TABLE IF NOT EXISTS hospitals (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT UNIQUE NOT NULL,
    location POINT NOT NULL,
    phone TEXT,
    available_beds INTEGER DEFAULT 0,
    specializations TEXT[] DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_hospitals_location ON hospitals USING GIST(location);

-- ==========================================
-- 10. CREATE NOTIFICATIONS TABLE
-- ==========================================
CREATE TABLE IF NOT EXISTS notifications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    recipient_id UUID REFERENCES profiles(id) ON DELETE CASCADE NOT NULL,
    notification_type TEXT NOT NULL,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    action_url TEXT,
    read_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_notifications_recipient ON notifications(recipient_id);
CREATE INDEX IF NOT EXISTS idx_notifications_created ON notifications(created_at);

-- ==========================================
-- 11. CREATE MEDICAL RECORDS TABLE
-- ==========================================
CREATE TABLE IF NOT EXISTS medical_records (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID REFERENCES patient_profiles(id) ON DELETE CASCADE NOT NULL,
    record_type TEXT NOT NULL,
    title TEXT NOT NULL,
    summary TEXT,
    findings TEXT,
    recommendations TEXT,
    file_url TEXT,
    created_by UUID REFERENCES doctor_profiles(id),
    is_archived BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_medical_records_patient ON medical_records(patient_id);
CREATE INDEX IF NOT EXISTS idx_medical_records_type ON medical_records(record_type);

-- ==========================================
-- SEED DATA
-- ==========================================

-- Insert sample medicines
INSERT INTO medicines (name, quantity_available, price, manufacturer, requires_prescription, category) VALUES
('Aspirin 500mg', 50, 150, 'Bayer', false, 'Pain Relief'),
('Amoxicillin 250mg', 30, 450, 'GSK', true, 'Antibiotic'),
('Ibuprofen 400mg', 100, 250, 'Pfizer', false, 'Pain Relief'),
('Paracetamol 500mg', 150, 120, 'Novartis', false, 'Fever/Pain'),
('Metformin 500mg', 200, 600, 'Cipla', true, 'Diabetes'),
('Atenolol 50mg', 75, 800, 'AstraZeneca', true, 'Blood Pressure'),
('Lisinopril 10mg', 60, 1200, 'Merck', true, 'Blood Pressure'),
('Omeprazole 20mg', 90, 350, 'AbbVie', true, 'Gastric')
ON CONFLICT (name) DO NOTHING;

-- Insert sample ambulances
INSERT INTO ambulances (vehicle_number, driver_name, driver_phone, status, equipment_type) VALUES
('AMB-001', 'Raj Kumar', '+91-9876543210', 'available', '["oxygen", "stretcher", "defibrillator"]'::text[]),
('AMB-002', 'Priya Singh', '+91-9876543211', 'available', '["oxygen", "stretcher"]'::text[]),
('AMB-003', 'Amit Patel', '+91-9876543212', 'available', '["oxygen", "stretcher", "defibrillator", "trauma_kit"]'::text[])
ON CONFLICT (vehicle_number) DO NOTHING;

-- Insert sample hospitals
INSERT INTO hospitals (name, location, phone, available_beds, specializations) VALUES
('City Medical Center', POINT(28.6139, 77.2090), '+91-2267890123', 150, '["Cardiology", "Pediatrics", "General"]'::text[]),
('Metro Hospital', POINT(28.5355, 77.3910), '+91-2267890124', 200, '["Orthopedics", "Neurology", "General"]'::text[]),
('Apollo Health', POINT(28.4595, 77.0266), '+91-2267890125', 100, '["Oncology", "Cardiology", "General"]'::text[])
ON CONFLICT (name) DO NOTHING;

-- ==========================================
-- 12. CREATE USER ADDRESSES TABLE
-- ==========================================
CREATE TABLE IF NOT EXISTS user_addresses (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES auth.users(id) ON DELETE CASCADE NOT NULL,
    address_type TEXT NOT NULL CHECK (address_type IN ('home', 'work', 'other')),
    address_line1 TEXT NOT NULL,
    address_line2 TEXT,
    city TEXT NOT NULL,
    state TEXT NOT NULL,
    zip_code TEXT NOT NULL,
    is_default BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- ==========================================
-- 13. CREATE CART TABLE
-- ==========================================
CREATE TABLE IF NOT EXISTS cart (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES auth.users(id) ON DELETE CASCADE NOT NULL UNIQUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- ==========================================
-- 14. CREATE CART ITEMS TABLE
-- ==========================================
CREATE TABLE IF NOT EXISTS cart_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    cart_id UUID REFERENCES cart(id) ON DELETE CASCADE NOT NULL,
    medicine_id UUID REFERENCES medicines(id) ON DELETE CASCADE NOT NULL,
    quantity INTEGER NOT NULL DEFAULT 1 CHECK (quantity > 0),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(cart_id, medicine_id)
);

-- ==========================================
-- SCHEMA COMPLETE
-- ==========================================

COMMIT;

-- Now insert test profiles manually or via API:
-- Email: john.doe@example.com (patient)
-- Email: dr.rajesh@example.com (doctor)
-- Email: dr.priya@example.com (doctor)
-- Email: jane.smith@example.com (patient)
