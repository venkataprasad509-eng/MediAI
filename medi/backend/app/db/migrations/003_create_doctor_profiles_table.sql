-- Migration 003: Create doctor_profiles table
-- Extended profile information specific to doctors

CREATE TABLE IF NOT EXISTS doctor_profiles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES profiles(id) ON DELETE CASCADE UNIQUE NOT NULL,
    
    -- Professional information
    specialty TEXT NOT NULL CHECK (specialty IN (
        'general_medicine', 'cardiology', 'dermatology', 'neurology', 'orthopedics',
        'pediatrics', 'psychiatry', 'radiology', 'surgery', 'gynecology', 'urology',
        'oncology', 'ophthalmology', 'ent', 'anesthesiology'
    )),
    license_number TEXT NOT NULL UNIQUE,
    years_experience INTEGER NOT NULL CHECK (years_experience >= 0),
    
    -- Education and certifications
    education TEXT[] DEFAULT '{}',
    certifications TEXT[] DEFAULT '{}',
    hospital_affiliations TEXT[] DEFAULT '{}',
    
    -- Consultation details
    consultation_fee NUMERIC(10,2) NOT NULL CHECK (consultation_fee >= 0),
    bio TEXT,
    languages TEXT[] DEFAULT '{"English"}',
    
    -- Location
    address TEXT,
    city TEXT,
    state TEXT,
    zip_code TEXT,
    
    -- Performance metrics
    rating NUMERIC(3,2) DEFAULT 0.0 CHECK (rating >= 0 AND rating <= 5),
    total_reviews INTEGER DEFAULT 0 CHECK (total_reviews >= 0),
    total_consultations INTEGER DEFAULT 0 CHECK (total_consultations >= 0),
    
    -- Verification status
    verification_status TEXT DEFAULT 'pending' CHECK (verification_status IN ('pending', 'verified', 'rejected')),
    verification_documents TEXT[] DEFAULT '{}',
    verified_at TIMESTAMPTZ,
    verified_by UUID REFERENCES profiles(id),
    rejection_reason TEXT,
    
    -- Availability flags
    is_available_online BOOLEAN DEFAULT TRUE,
    is_available_in_person BOOLEAN DEFAULT TRUE,
    
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Ensure only doctors can have doctor profiles
ALTER TABLE doctor_profiles ADD CONSTRAINT doctor_profiles_role_check 
CHECK (
    (SELECT role FROM profiles WHERE id = user_id) = 'doctor'
);

-- Create indexes
CREATE INDEX IF NOT EXISTS idx_doctor_profiles_user_id ON doctor_profiles(user_id);
CREATE INDEX IF NOT EXISTS idx_doctor_profiles_specialty ON doctor_profiles(specialty);
CREATE INDEX IF NOT EXISTS idx_doctor_profiles_verification_status ON doctor_profiles(verification_status);
CREATE INDEX IF NOT EXISTS idx_doctor_profiles_city ON doctor_profiles(city);
CREATE INDEX IF NOT EXISTS idx_doctor_profiles_rating ON doctor_profiles(rating);
CREATE INDEX IF NOT EXISTS idx_doctor_profiles_consultation_fee ON doctor_profiles(consultation_fee);
CREATE INDEX IF NOT EXISTS idx_doctor_profiles_availability ON doctor_profiles(is_available_online, is_available_in_person);

-- Full-text search index for doctor search
CREATE INDEX IF NOT EXISTS idx_doctor_profiles_search ON doctor_profiles 
USING gin(to_tsvector('english', 
    COALESCE(bio, '') || ' ' || 
    array_to_string(education, ' ') || ' ' ||
    array_to_string(certifications, ' ') || ' ' ||
    array_to_string(hospital_affiliations, ' ')
));

-- Updated at trigger
CREATE TRIGGER update_doctor_profiles_updated_at 
    BEFORE UPDATE ON doctor_profiles 
    FOR EACH ROW 
    EXECUTE FUNCTION update_updated_at_column();

-- Enable RLS
ALTER TABLE doctor_profiles ENABLE ROW LEVEL SECURITY;

-- RLS Policies
CREATE POLICY "Doctors can view own profile" ON doctor_profiles
    FOR SELECT USING (auth.uid() = user_id);

CREATE POLICY "Doctors can update own profile" ON doctor_profiles
    FOR UPDATE USING (auth.uid() = user_id);

CREATE POLICY "Everyone can view verified doctor profiles" ON doctor_profiles
    FOR SELECT USING (verification_status = 'verified');

CREATE POLICY "Admins can view all doctor profiles" ON doctor_profiles
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM profiles 
            WHERE id = auth.uid() AND role = 'admin'
        )
    );

-- Function to update verification status
CREATE OR REPLACE FUNCTION verify_doctor(
    doctor_user_id UUID,
    verification_status_new TEXT,
    rejection_reason_new TEXT DEFAULT NULL
)
RETURNS VOID AS $$
BEGIN
    UPDATE doctor_profiles 
    SET 
        verification_status = verification_status_new,
        verified_at = CASE WHEN verification_status_new = 'verified' THEN NOW() ELSE NULL END,
        verified_by = CASE WHEN verification_status_new = 'verified' THEN auth.uid() ELSE NULL END,
        rejection_reason = rejection_reason_new,
        updated_at = NOW()
    WHERE user_id = doctor_user_id;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

COMMENT ON TABLE doctor_profiles IS 'Extended profile information for doctors including specialties, verification, and performance metrics';