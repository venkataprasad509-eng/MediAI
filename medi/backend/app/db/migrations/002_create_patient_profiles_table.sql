-- Migration 002: Create patient_profiles table
-- Extended profile information specific to patients

CREATE TABLE IF NOT EXISTS patient_profiles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES profiles(id) ON DELETE CASCADE UNIQUE NOT NULL,
    date_of_birth DATE,
    gender TEXT CHECK (gender IN ('male', 'female', 'other')),
    blood_type TEXT CHECK (blood_type IN ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-')),
    height_cm INTEGER CHECK (height_cm > 0 AND height_cm < 300),
    weight_kg NUMERIC(5,2) CHECK (weight_kg > 0 AND weight_kg < 1000),
    
    -- Emergency contact
    emergency_contact_name TEXT,
    emergency_contact_phone TEXT,
    
    -- Medical information
    medical_conditions TEXT[] DEFAULT '{}',
    allergies TEXT[] DEFAULT '{}',
    current_medications TEXT[] DEFAULT '{}',
    
    -- Insurance information
    insurance_provider TEXT,
    insurance_policy_number TEXT,
    
    -- Address information
    address TEXT,
    city TEXT,
    state TEXT,
    zip_code TEXT,
    
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Ensure only patients can have patient profiles
ALTER TABLE patient_profiles ADD CONSTRAINT patient_profiles_role_check 
CHECK (
    (SELECT role FROM profiles WHERE id = user_id) = 'patient'
);

-- Create indexes
CREATE INDEX IF NOT EXISTS idx_patient_profiles_user_id ON patient_profiles(user_id);
CREATE INDEX IF NOT EXISTS idx_patient_profiles_date_of_birth ON patient_profiles(date_of_birth);
CREATE INDEX IF NOT EXISTS idx_patient_profiles_city ON patient_profiles(city);
CREATE INDEX IF NOT EXISTS idx_patient_profiles_zip_code ON patient_profiles(zip_code);

-- Updated at trigger
CREATE TRIGGER update_patient_profiles_updated_at 
    BEFORE UPDATE ON patient_profiles 
    FOR EACH ROW 
    EXECUTE FUNCTION update_updated_at_column();

-- Enable RLS
ALTER TABLE patient_profiles ENABLE ROW LEVEL SECURITY;

-- RLS Policies
CREATE POLICY "Patients can view own profile" ON patient_profiles
    FOR SELECT USING (auth.uid() = user_id);

CREATE POLICY "Patients can update own profile" ON patient_profiles
    FOR UPDATE USING (auth.uid() = user_id);

CREATE POLICY "Doctors can view patient profiles for their appointments" ON patient_profiles
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM profiles p
            JOIN appointments a ON (a.doctor_id = p.id OR a.patient_id = p.id)
            WHERE p.id = auth.uid() AND p.role = 'doctor'
            AND a.patient_id = patient_profiles.user_id
        )
    );

CREATE POLICY "Admins can view all patient profiles" ON patient_profiles
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM profiles 
            WHERE id = auth.uid() AND role = 'admin'
        )
    );

COMMENT ON TABLE patient_profiles IS 'Extended profile information for patients including medical history and demographics';