-- Migration 005: Create appointments table
-- Manages all appointment bookings and their lifecycle

CREATE TABLE IF NOT EXISTS appointments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Appointment parties
    patient_id UUID REFERENCES profiles(id) ON DELETE CASCADE NOT NULL,
    doctor_id UUID REFERENCES profiles(id) ON DELETE CASCADE NOT NULL,
    
    -- Appointment details
    availability_slot_id UUID REFERENCES doctor_availability(id) ON DELETE SET NULL,
    scheduled_date DATE NOT NULL,
    scheduled_time TIME NOT NULL,
    duration_minutes INTEGER DEFAULT 30 CHECK (duration_minutes > 0),
    
    -- Appointment type and reason
    consultation_type TEXT NOT NULL CHECK (consultation_type IN ('online', 'in_person')),
    reason TEXT NOT NULL,
    symptoms TEXT[] DEFAULT '{}',
    
    -- Status management
    status TEXT DEFAULT 'scheduled' CHECK (status IN (
        'scheduled', 'confirmed', 'in_progress', 'completed', 'cancelled', 'no_show'
    )),
    
    -- Cancellation details
    cancelled_at TIMESTAMPTZ,
    cancelled_by UUID REFERENCES profiles(id),
    cancellation_reason TEXT,
    
    -- Completion details
    completed_at TIMESTAMPTZ,
    consultation_notes TEXT,
    diagnosis TEXT,
    
    -- Follow-up information
    follow_up_required BOOLEAN DEFAULT FALSE,
    follow_up_date DATE,
    follow_up_notes TEXT,
    
    -- Payment information
    consultation_fee NUMERIC(10,2),
    payment_status TEXT DEFAULT 'pending' CHECK (payment_status IN ('pending', 'paid', 'refunded')),
    payment_id TEXT,
    
    -- Telemedicine details
    video_room_id TEXT,
    video_room_token TEXT,
    
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Ensure patient_id references a patient and doctor_id references a doctor
ALTER TABLE appointments ADD CONSTRAINT appointments_patient_check 
CHECK (
    (SELECT role FROM profiles WHERE id = patient_id) = 'patient'
);

ALTER TABLE appointments ADD CONSTRAINT appointments_doctor_check 
CHECK (
    (SELECT role FROM profiles WHERE id = doctor_id) = 'doctor'
);

-- Ensure scheduled datetime is in the future (for new appointments)
ALTER TABLE appointments ADD CONSTRAINT appointments_future_check 
CHECK (
    scheduled_date > CURRENT_DATE 
    OR (scheduled_date = CURRENT_DATE AND scheduled_time > CURRENT_TIME)
    OR status != 'scheduled'
);

-- Create indexes
CREATE INDEX IF NOT EXISTS idx_appointments_patient_id ON appointments(patient_id);
CREATE INDEX IF NOT EXISTS idx_appointments_doctor_id ON appointments(doctor_id);
CREATE INDEX IF NOT EXISTS idx_appointments_scheduled_date ON appointments(scheduled_date);
CREATE INDEX IF NOT EXISTS idx_appointments_status ON appointments(status);
CREATE INDEX IF NOT EXISTS idx_appointments_consultation_type ON appointments(consultation_type);
CREATE INDEX IF NOT EXISTS idx_appointments_payment_status ON appointments(payment_status);
CREATE INDEX IF NOT EXISTS idx_appointments_availability_slot_id ON appointments(availability_slot_id);

-- Composite index for finding upcoming appointments
CREATE INDEX IF NOT EXISTS idx_appointments_upcoming 
ON appointments(patient_id, doctor_id, scheduled_date, status) 
WHERE status IN ('scheduled', 'confirmed', 'in_progress');

-- Updated at trigger
CREATE TRIGGER update_appointments_updated_at 
    BEFORE UPDATE ON appointments 
    FOR EACH ROW 
    EXECUTE FUNCTION update_updated_at_column();

-- Enable RLS
ALTER TABLE appointments ENABLE ROW LEVEL SECURITY;

-- RLS Policies
CREATE POLICY "Patients can view own appointments" ON appointments
    FOR SELECT USING (auth.uid() = patient_id);

CREATE POLICY "Doctors can view their appointments" ON appointments
    FOR SELECT USING (auth.uid() = doctor_id);

CREATE POLICY "Patients can update own appointments" ON appointments
    FOR UPDATE USING (
        auth.uid() = patient_id 
        AND status IN ('scheduled', 'confirmed')
    );

CREATE POLICY "Doctors can update their appointments" ON appointments
    FOR UPDATE USING (auth.uid() = doctor_id);

CREATE POLICY "Patients can create appointments" ON appointments
    FOR INSERT WITH CHECK (auth.uid() = patient_id);

CREATE POLICY "Admins can view all appointments" ON appointments
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM profiles 
            WHERE id = auth.uid() AND role = 'admin'
        )
    );

-- Function to create an appointment with slot booking
CREATE OR REPLACE FUNCTION create_appointment(
    p_patient_id UUID,
    p_doctor_id UUID,
    p_availability_slot_id UUID,
    p_reason TEXT,
    p_consultation_type TEXT,
    p_symptoms TEXT[] DEFAULT '{}'
)
RETURNS UUID AS $$
DECLARE
    appointment_id UUID;
    slot_record RECORD;
    slot_booked BOOLEAN;
BEGIN
    -- Get slot details
    SELECT da.*, dp.consultation_fee
    INTO slot_record
    FROM doctor_availability da
    JOIN doctor_profiles dp ON dp.user_id = da.doctor_id
    WHERE da.id = p_availability_slot_id;
    
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Availability slot not found';
    END IF;
    
    -- Check if slot matches consultation type
    IF slot_record.consultation_type != 'both' 
       AND slot_record.consultation_type != p_consultation_type THEN
        RAISE EXCEPTION 'Consultation type not available for this slot';
    END IF;
    
    -- Try to book the slot
    SELECT book_availability_slot(p_availability_slot_id) INTO slot_booked;
    
    IF NOT slot_booked THEN
        RAISE EXCEPTION 'Slot is no longer available';
    END IF;
    
    -- Create the appointment
    INSERT INTO appointments (
        patient_id,
        doctor_id,
        availability_slot_id,
        scheduled_date,
        scheduled_time,
        consultation_type,
        reason,
        symptoms,
        consultation_fee,
        status
    ) VALUES (
        p_patient_id,
        p_doctor_id,
        p_availability_slot_id,
        slot_record.date,
        slot_record.start_time,
        p_consultation_type,
        p_reason,
        p_symptoms,
        slot_record.consultation_fee,
        'scheduled'
    ) RETURNING id INTO appointment_id;
    
    RETURN appointment_id;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to cancel an appointment
CREATE OR REPLACE FUNCTION cancel_appointment(
    p_appointment_id UUID,
    p_cancelled_by UUID,
    p_cancellation_reason TEXT DEFAULT NULL
)
RETURNS BOOLEAN AS $$
DECLARE
    appointment_record RECORD;
BEGIN
    -- Get appointment details
    SELECT * INTO appointment_record
    FROM appointments
    WHERE id = p_appointment_id
    FOR UPDATE;
    
    IF NOT FOUND THEN
        RETURN FALSE;
    END IF;
    
    -- Check if appointment can be cancelled
    IF appointment_record.status NOT IN ('scheduled', 'confirmed') THEN
        RAISE EXCEPTION 'Appointment cannot be cancelled in current status: %', appointment_record.status;
    END IF;
    
    -- Release the availability slot
    IF appointment_record.availability_slot_id IS NOT NULL THEN
        PERFORM release_availability_slot(appointment_record.availability_slot_id);
    END IF;
    
    -- Update appointment status
    UPDATE appointments
    SET 
        status = 'cancelled',
        cancelled_at = NOW(),
        cancelled_by = p_cancelled_by,
        cancellation_reason = p_cancellation_reason,
        updated_at = NOW()
    WHERE id = p_appointment_id;
    
    RETURN TRUE;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to complete an appointment
CREATE OR REPLACE FUNCTION complete_appointment(
    p_appointment_id UUID,
    p_consultation_notes TEXT DEFAULT NULL,
    p_diagnosis TEXT DEFAULT NULL,
    p_follow_up_required BOOLEAN DEFAULT FALSE,
    p_follow_up_date DATE DEFAULT NULL,
    p_follow_up_notes TEXT DEFAULT NULL
)
RETURNS BOOLEAN AS $$
BEGIN
    UPDATE appointments
    SET 
        status = 'completed',
        completed_at = NOW(),
        consultation_notes = p_consultation_notes,
        diagnosis = p_diagnosis,
        follow_up_required = p_follow_up_required,
        follow_up_date = p_follow_up_date,
        follow_up_notes = p_follow_up_notes,
        updated_at = NOW()
    WHERE id = p_appointment_id
    AND status = 'in_progress';
    
    RETURN FOUND;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

COMMENT ON TABLE appointments IS 'All appointment bookings with lifecycle management and telemedicine support';