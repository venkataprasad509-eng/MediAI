-- Migration 004: Create doctor_availability table
-- Manages doctor availability slots for appointments

CREATE TABLE IF NOT EXISTS doctor_availability (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    doctor_id UUID REFERENCES profiles(id) ON DELETE CASCADE NOT NULL,
    
    -- Time slot information
    date DATE NOT NULL,
    start_time TIME NOT NULL,
    end_time TIME NOT NULL,
    
    -- Availability details
    is_available BOOLEAN DEFAULT TRUE,
    consultation_type TEXT NOT NULL CHECK (consultation_type IN ('online', 'in_person', 'both')),
    max_appointments INTEGER DEFAULT 1 CHECK (max_appointments > 0),
    current_appointments INTEGER DEFAULT 0 CHECK (current_appointments >= 0),
    
    -- Slot metadata
    notes TEXT,
    
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Ensure doctor_id references a doctor profile
ALTER TABLE doctor_availability ADD CONSTRAINT doctor_availability_doctor_check 
CHECK (
    (SELECT role FROM profiles WHERE id = doctor_id) = 'doctor'
);

-- Ensure end_time is after start_time
ALTER TABLE doctor_availability ADD CONSTRAINT doctor_availability_time_check 
CHECK (end_time > start_time);

-- Ensure current_appointments doesn't exceed max_appointments
ALTER TABLE doctor_availability ADD CONSTRAINT doctor_availability_appointments_check 
CHECK (current_appointments <= max_appointments);

-- Create unique constraint to prevent overlapping slots for same doctor
CREATE UNIQUE INDEX IF NOT EXISTS idx_doctor_availability_unique_slot 
ON doctor_availability(doctor_id, date, start_time, end_time);

-- Create indexes for queries
CREATE INDEX IF NOT EXISTS idx_doctor_availability_doctor_id ON doctor_availability(doctor_id);
CREATE INDEX IF NOT EXISTS idx_doctor_availability_date ON doctor_availability(date);
CREATE INDEX IF NOT EXISTS idx_doctor_availability_is_available ON doctor_availability(is_available);
CREATE INDEX IF NOT EXISTS idx_doctor_availability_consultation_type ON doctor_availability(consultation_type);

-- Composite index for finding available slots
CREATE INDEX IF NOT EXISTS idx_doctor_availability_search 
ON doctor_availability(doctor_id, date, is_available, consultation_type) 
WHERE is_available = true;

-- Updated at trigger
CREATE TRIGGER update_doctor_availability_updated_at 
    BEFORE UPDATE ON doctor_availability 
    FOR EACH ROW 
    EXECUTE FUNCTION update_updated_at_column();

-- Enable RLS
ALTER TABLE doctor_availability ENABLE ROW LEVEL SECURITY;

-- RLS Policies
CREATE POLICY "Doctors can manage own availability" ON doctor_availability
    FOR ALL USING (auth.uid() = doctor_id);

CREATE POLICY "Everyone can view available slots" ON doctor_availability
    FOR SELECT USING (is_available = true);

CREATE POLICY "Admins can view all availability" ON doctor_availability
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM profiles 
            WHERE id = auth.uid() AND role = 'admin'
        )
    );

-- Function to check if slot is available for booking
CREATE OR REPLACE FUNCTION is_slot_available(
    slot_id UUID
)
RETURNS BOOLEAN AS $$
DECLARE
    slot_record RECORD;
BEGIN
    SELECT * INTO slot_record 
    FROM doctor_availability 
    WHERE id = slot_id;
    
    IF NOT FOUND THEN
        RETURN FALSE;
    END IF;
    
    RETURN slot_record.is_available 
           AND slot_record.current_appointments < slot_record.max_appointments
           AND slot_record.date >= CURRENT_DATE;
END;
$$ LANGUAGE plpgsql;

-- Function to book a slot (increment current_appointments)
CREATE OR REPLACE FUNCTION book_availability_slot(
    slot_id UUID
)
RETURNS BOOLEAN AS $$
DECLARE
    slot_record RECORD;
BEGIN
    -- Lock the row for update
    SELECT * INTO slot_record 
    FROM doctor_availability 
    WHERE id = slot_id 
    FOR UPDATE;
    
    IF NOT FOUND THEN
        RETURN FALSE;
    END IF;
    
    -- Check if slot is still available
    IF NOT slot_record.is_available 
       OR slot_record.current_appointments >= slot_record.max_appointments
       OR slot_record.date < CURRENT_DATE THEN
        RETURN FALSE;
    END IF;
    
    -- Update current appointments
    UPDATE doctor_availability 
    SET 
        current_appointments = current_appointments + 1,
        updated_at = NOW()
    WHERE id = slot_id;
    
    RETURN TRUE;
END;
$$ LANGUAGE plpgsql;

-- Function to release a slot (decrement current_appointments)
CREATE OR REPLACE FUNCTION release_availability_slot(
    slot_id UUID
)
RETURNS BOOLEAN AS $$
BEGIN
    UPDATE doctor_availability 
    SET 
        current_appointments = GREATEST(0, current_appointments - 1),
        updated_at = NOW()
    WHERE id = slot_id;
    
    RETURN FOUND;
END;
$$ LANGUAGE plpgsql;

COMMENT ON TABLE doctor_availability IS 'Doctor availability slots for appointment booking';