-- Migration 008: Create prescriptions and medical records tables

-- Prescriptions issued during consultations
CREATE TABLE IF NOT EXISTS prescriptions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Prescription details
    appointment_id UUID REFERENCES appointments(id) ON DELETE CASCADE NOT NULL,
    patient_id UUID REFERENCES profiles(id) ON DELETE CASCADE NOT NULL,
    doctor_id UUID REFERENCES profiles(id) ON DELETE CASCADE NOT NULL,
    
    -- Prescription metadata
    prescription_number TEXT UNIQUE NOT NULL,
    issue_date DATE DEFAULT CURRENT_DATE,
    expiry_date DATE,
    
    -- Medical information
    diagnosis TEXT,
    symptoms TEXT[],
    notes TEXT,
    follow_up_instructions TEXT,
    
    -- AI-generated summary
    plain_language_summary TEXT,
    key_instructions TEXT[],
    warnings TEXT[],
    
    -- Prescription status
    status TEXT DEFAULT 'active' CHECK (status IN ('active', 'fulfilled', 'expired', 'cancelled')),
    
    -- PDF generation
    pdf_generated BOOLEAN DEFAULT FALSE,
    pdf_url TEXT,
    pdf_generated_at TIMESTAMPTZ,
    
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Prescribed medications within prescriptions
CREATE TABLE IF NOT EXISTS prescribed_medications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    prescription_id UUID REFERENCES prescriptions(id) ON DELETE CASCADE NOT NULL,
    
    -- Medication details
    medicine_name TEXT NOT NULL,
    generic_name TEXT,
    strength TEXT,
    dosage_form TEXT,
    
    -- Dosage instructions
    dosage TEXT NOT NULL, -- e.g., "500mg"
    frequency TEXT NOT NULL, -- e.g., "twice daily", "every 6 hours"
    duration TEXT NOT NULL, -- e.g., "7 days", "2 weeks"
    route TEXT DEFAULT 'oral', -- oral, topical, injection, etc.
    
    -- Special instructions
    instructions TEXT, -- e.g., "Take with food", "Apply to affected area"
    timing TEXT, -- e.g., "morning and evening", "before meals"
    
    -- Quantity and refills
    quantity INTEGER, -- Total quantity prescribed
    refills_allowed INTEGER DEFAULT 0,
    refills_used INTEGER DEFAULT 0,
    
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Medical records and documents
CREATE TABLE IF NOT EXISTS medical_records (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Record ownership
    patient_id UUID REFERENCES profiles(id) ON DELETE CASCADE NOT NULL,
    doctor_id UUID REFERENCES profiles(id) ON DELETE CASCADE,
    appointment_id UUID REFERENCES appointments(id) ON DELETE SET NULL,
    
    -- Record details
    record_type TEXT NOT NULL CHECK (record_type IN (
        'consultation_note', 'lab_result', 'imaging_report', 'prescription',
        'vaccination_record', 'surgery_report', 'discharge_summary', 'other'
    )),
    title TEXT NOT NULL,
    content TEXT,
    
    -- File attachment
    file_url TEXT,
    file_name TEXT,
    file_type TEXT,
    file_size INTEGER,
    
    -- AI-generated summary
    ai_summary TEXT,
    key_findings TEXT[],
    follow_up_instructions TEXT[],
    
    -- Record metadata
    record_date DATE DEFAULT CURRENT_DATE,
    is_sensitive BOOLEAN DEFAULT FALSE, -- For sensitive records requiring extra permissions
    
    -- Sharing and access
    shared_with_doctors UUID[], -- Array of doctor IDs who can access this record
    access_level TEXT DEFAULT 'private' CHECK (access_level IN ('private', 'shared', 'emergency')),
    
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Generate unique prescription numbers
CREATE SEQUENCE IF NOT EXISTS prescription_number_seq START 1000;

-- Function to generate prescription number
CREATE OR REPLACE FUNCTION generate_prescription_number()
RETURNS TEXT AS $$
BEGIN
    RETURN 'RX' || LPAD(nextval('prescription_number_seq')::TEXT, 8, '0');
END;
$$ LANGUAGE plpgsql;

-- Trigger to auto-generate prescription number
CREATE OR REPLACE FUNCTION set_prescription_number()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.prescription_number IS NULL OR NEW.prescription_number = '' THEN
        NEW.prescription_number = generate_prescription_number();
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER prescriptions_set_prescription_number
    BEFORE INSERT ON prescriptions
    FOR EACH ROW
    EXECUTE FUNCTION set_prescription_number();

-- Ensure prescription expiry date is after issue date
ALTER TABLE prescriptions ADD CONSTRAINT prescriptions_date_check 
CHECK (expiry_date IS NULL OR expiry_date > issue_date);

-- Ensure patient and doctor roles
ALTER TABLE prescriptions ADD CONSTRAINT prescriptions_patient_check 
CHECK ((SELECT role FROM profiles WHERE id = patient_id) = 'patient');

ALTER TABLE prescriptions ADD CONSTRAINT prescriptions_doctor_check 
CHECK ((SELECT role FROM profiles WHERE id = doctor_id) = 'doctor');

ALTER TABLE medical_records ADD CONSTRAINT medical_records_patient_check 
CHECK ((SELECT role FROM profiles WHERE id = patient_id) = 'patient');

-- Create indexes
CREATE INDEX IF NOT EXISTS idx_prescriptions_appointment_id ON prescriptions(appointment_id);
CREATE INDEX IF NOT EXISTS idx_prescriptions_patient_id ON prescriptions(patient_id);
CREATE INDEX IF NOT EXISTS idx_prescriptions_doctor_id ON prescriptions(doctor_id);
CREATE INDEX IF NOT EXISTS idx_prescriptions_prescription_number ON prescriptions(prescription_number);
CREATE INDEX IF NOT EXISTS idx_prescriptions_status ON prescriptions(status);
CREATE INDEX IF NOT EXISTS idx_prescriptions_issue_date ON prescriptions(issue_date);

CREATE INDEX IF NOT EXISTS idx_prescribed_medications_prescription_id ON prescribed_medications(prescription_id);

CREATE INDEX IF NOT EXISTS idx_medical_records_patient_id ON medical_records(patient_id);
CREATE INDEX IF NOT EXISTS idx_medical_records_doctor_id ON medical_records(doctor_id);
CREATE INDEX IF NOT EXISTS idx_medical_records_appointment_id ON medical_records(appointment_id);
CREATE INDEX IF NOT EXISTS idx_medical_records_record_type ON medical_records(record_type);
CREATE INDEX IF NOT EXISTS idx_medical_records_record_date ON medical_records(record_date);
CREATE INDEX IF NOT EXISTS idx_medical_records_access_level ON medical_records(access_level);

-- Full-text search for medical records
CREATE INDEX IF NOT EXISTS idx_medical_records_search ON medical_records 
USING gin(to_tsvector('english', 
    COALESCE(title, '') || ' ' || 
    COALESCE(content, '') || ' ' ||
    COALESCE(ai_summary, '')
));

-- Updated at triggers
CREATE TRIGGER update_prescriptions_updated_at 
    BEFORE UPDATE ON prescriptions 
    FOR EACH ROW 
    EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_medical_records_updated_at 
    BEFORE UPDATE ON medical_records 
    FOR EACH ROW 
    EXECUTE FUNCTION update_updated_at_column();

-- Enable RLS
ALTER TABLE prescriptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE prescribed_medications ENABLE ROW LEVEL SECURITY;
ALTER TABLE medical_records ENABLE ROW LEVEL SECURITY;

-- RLS Policies for prescriptions
CREATE POLICY "Patients can view own prescriptions" ON prescriptions
    FOR SELECT USING (auth.uid() = patient_id);

CREATE POLICY "Doctors can view prescriptions they issued" ON prescriptions
    FOR SELECT USING (auth.uid() = doctor_id);

CREATE POLICY "Doctors can create prescriptions" ON prescriptions
    FOR INSERT WITH CHECK (auth.uid() = doctor_id);

CREATE POLICY "Doctors can update own prescriptions" ON prescriptions
    FOR UPDATE USING (auth.uid() = doctor_id);

CREATE POLICY "Admins can view all prescriptions" ON prescriptions
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM profiles 
            WHERE id = auth.uid() AND role = 'admin'
        )
    );

-- RLS Policies for prescribed_medications
CREATE POLICY "Prescribed medications inherit prescription permissions" ON prescribed_medications
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM prescriptions p
            WHERE p.id = prescribed_medications.prescription_id
            AND (
                p.patient_id = auth.uid()
                OR p.doctor_id = auth.uid()
                OR EXISTS (
                    SELECT 1 FROM profiles pr
                    WHERE pr.id = auth.uid() AND pr.role = 'admin'
                )
            )
        )
    );

-- RLS Policies for medical_records
CREATE POLICY "Patients can view own records" ON medical_records
    FOR SELECT USING (auth.uid() = patient_id);

CREATE POLICY "Patients can upload own records" ON medical_records
    FOR INSERT WITH CHECK (auth.uid() = patient_id);

CREATE POLICY "Patients can update own records" ON medical_records
    FOR UPDATE USING (auth.uid() = patient_id);

CREATE POLICY "Doctors can view records they created" ON medical_records
    FOR SELECT USING (auth.uid() = doctor_id);

CREATE POLICY "Doctors can view shared records" ON medical_records
    FOR SELECT USING (
        access_level = 'shared' 
        AND auth.uid() = ANY(shared_with_doctors)
        AND EXISTS (
            SELECT 1 FROM profiles 
            WHERE id = auth.uid() AND role = 'doctor'
        )
    );

CREATE POLICY "Emergency access to records" ON medical_records
    FOR SELECT USING (
        access_level = 'emergency'
        AND EXISTS (
            SELECT 1 FROM profiles 
            WHERE id = auth.uid() AND role IN ('doctor', 'admin')
        )
    );

CREATE POLICY "Admins can view all records" ON medical_records
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM profiles 
            WHERE id = auth.uid() AND role = 'admin'
        )
    );

-- Function to create prescription with medications
CREATE OR REPLACE FUNCTION create_prescription_with_medications(
    p_appointment_id UUID,
    p_patient_id UUID,
    p_doctor_id UUID,
    p_diagnosis TEXT DEFAULT NULL,
    p_symptoms TEXT[] DEFAULT '{}',
    p_notes TEXT DEFAULT NULL,
    p_medications JSONB, -- Array of medication objects
    p_follow_up_instructions TEXT DEFAULT NULL
)
RETURNS UUID AS $$
DECLARE
    prescription_id UUID;
    medication RECORD;
    expiry_date DATE;
BEGIN
    -- Set expiry date to 6 months from issue date (standard for most prescriptions)
    expiry_date := CURRENT_DATE + INTERVAL '6 months';
    
    -- Create the prescription
    INSERT INTO prescriptions (
        appointment_id,
        patient_id,
        doctor_id,
        diagnosis,
        symptoms,
        notes,
        follow_up_instructions,
        expiry_date
    ) VALUES (
        p_appointment_id,
        p_patient_id,
        p_doctor_id,
        p_diagnosis,
        p_symptoms,
        p_notes,
        p_follow_up_instructions,
        expiry_date
    ) RETURNING id INTO prescription_id;
    
    -- Add prescribed medications
    FOR medication IN SELECT * FROM jsonb_to_recordset(p_medications) AS x(
        medicine_name TEXT,
        generic_name TEXT,
        strength TEXT,
        dosage_form TEXT,
        dosage TEXT,
        frequency TEXT,
        duration TEXT,
        route TEXT,
        instructions TEXT,
        timing TEXT,
        quantity INTEGER,
        refills_allowed INTEGER
    )
    LOOP
        INSERT INTO prescribed_medications (
            prescription_id,
            medicine_name,
            generic_name,
            strength,
            dosage_form,
            dosage,
            frequency,
            duration,
            route,
            instructions,
            timing,
            quantity,
            refills_allowed
        ) VALUES (
            prescription_id,
            medication.medicine_name,
            medication.generic_name,
            medication.strength,
            medication.dosage_form,
            medication.dosage,
            medication.frequency,
            medication.duration,
            COALESCE(medication.route, 'oral'),
            medication.instructions,
            medication.timing,
            medication.quantity,
            COALESCE(medication.refills_allowed, 0)
        );
    END LOOP;
    
    RETURN prescription_id;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to get prescription details with medications
CREATE OR REPLACE FUNCTION get_prescription_with_medications(
    p_prescription_id UUID
)
RETURNS JSONB AS $$
DECLARE
    prescription_data JSONB;
    medications_data JSONB;
BEGIN
    -- Get prescription details
    SELECT to_jsonb(p.*) INTO prescription_data
    FROM prescriptions p
    WHERE p.id = p_prescription_id;
    
    IF prescription_data IS NULL THEN
        RETURN NULL;
    END IF;
    
    -- Get medications for this prescription
    SELECT jsonb_agg(to_jsonb(pm.*)) INTO medications_data
    FROM prescribed_medications pm
    WHERE pm.prescription_id = p_prescription_id;
    
    -- Combine prescription and medications data
    prescription_data := prescription_data || jsonb_build_object('medications', COALESCE(medications_data, '[]'::jsonb));
    
    RETURN prescription_data;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to share medical record with doctors
CREATE OR REPLACE FUNCTION share_medical_record(
    p_record_id UUID,
    p_doctor_ids UUID[],
    p_access_level TEXT DEFAULT 'shared'
)
RETURNS BOOLEAN AS $$
BEGIN
    -- Verify all doctor_ids are actually doctors
    IF EXISTS (
        SELECT 1 FROM unnest(p_doctor_ids) AS doctor_id
        WHERE NOT EXISTS (
            SELECT 1 FROM profiles 
            WHERE id = doctor_id AND role = 'doctor'
        )
    ) THEN
        RAISE EXCEPTION 'One or more provided IDs are not doctors';
    END IF;
    
    -- Update the medical record
    UPDATE medical_records
    SET 
        shared_with_doctors = p_doctor_ids,
        access_level = p_access_level,
        updated_at = NOW()
    WHERE id = p_record_id
    AND patient_id = auth.uid(); -- Only patients can share their own records
    
    RETURN FOUND;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

COMMENT ON TABLE prescriptions IS 'Digital prescriptions issued during consultations with AI-generated summaries';
COMMENT ON TABLE prescribed_medications IS 'Individual medications within prescriptions with detailed dosage instructions';
COMMENT ON TABLE medical_records IS 'Patient medical records and documents with sharing capabilities';
COMMENT ON FUNCTION create_prescription_with_medications IS 'Create prescription with multiple medications in a single transaction';
COMMENT ON FUNCTION get_prescription_with_medications IS 'Get complete prescription data including medications';