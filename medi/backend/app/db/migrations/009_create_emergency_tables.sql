-- Migration 009: Create emergency services and ambulance tables

-- Emergency incidents
CREATE TABLE IF NOT EXISTS emergency_incidents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Incident details
    incident_number TEXT UNIQUE NOT NULL,
    patient_id UUID REFERENCES profiles(id) ON DELETE SET NULL,
    
    -- Location
    latitude NUMERIC(10,8) NOT NULL,
    longitude NUMERIC(11,8) NOT NULL,
    address TEXT,
    city TEXT,
    state TEXT,
    
    -- Emergency details
    emergency_type TEXT CHECK (emergency_type IN (
        'medical', 'accident', 'cardiac', 'respiratory', 'trauma',
        'stroke', 'poisoning', 'burns', 'psychiatric', 'other'
    )),
    severity_level TEXT DEFAULT 'medium' CHECK (severity_level IN ('low', 'medium', 'high', 'critical')),
    description TEXT,
    symptoms TEXT[],
    
    -- Status tracking
    status TEXT DEFAULT 'reported' CHECK (status IN (
        'reported', 'dispatched', 'en_route', 'on_scene', 'transporting', 'completed', 'cancelled'
    )),
    
    -- Assignment
    assigned_ambulance_id UUID,
    assigned_hospital_id UUID,
    
    -- Timing
    reported_at TIMESTAMPTZ DEFAULT NOW(),
    dispatched_at TIMESTAMPTZ,
    arrived_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    
    -- Response metrics
    response_time_minutes INTEGER, -- Time from report to arrival
    transport_time_minutes INTEGER, -- Time from pickup to hospital
    
    -- Reporting details
    reported_by UUID REFERENCES profiles(id),
    caller_phone TEXT,
    caller_relationship TEXT, -- self, family, witness, etc.
    
    -- Notes and updates
    notes TEXT,
    
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Ambulance fleet management
CREATE TABLE IF NOT EXISTS ambulances (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Vehicle details
    vehicle_number TEXT UNIQUE NOT NULL,
    vehicle_type TEXT DEFAULT 'basic' CHECK (vehicle_type IN ('basic', 'advanced', 'critical_care', 'air')),
    license_plate TEXT UNIQUE NOT NULL,
    
    -- Equipment and capabilities
    equipment_level TEXT DEFAULT 'bls' CHECK (equipment_level IN ('bls', 'als', 'critical_care')), -- Basic/Advanced Life Support
    has_ventilator BOOLEAN DEFAULT FALSE,
    has_defibrillator BOOLEAN DEFAULT TRUE,
    has_cardiac_monitor BOOLEAN DEFAULT FALSE,
    max_patients INTEGER DEFAULT 1,
    
    -- Current status
    status TEXT DEFAULT 'available' CHECK (status IN (
        'available', 'dispatched', 'en_route', 'on_scene', 'transporting', 
        'at_hospital', 'maintenance', 'offline'
    )),
    
    -- Location tracking
    current_latitude NUMERIC(10,8),
    current_longitude NUMERIC(11,8),
    current_address TEXT,
    last_location_update TIMESTAMPTZ,
    
    -- Assignment
    current_incident_id UUID REFERENCES emergency_incidents(id),
    home_base_hospital_id UUID,
    
    -- Crew information
    driver_id UUID REFERENCES profiles(id),
    paramedic_id UUID REFERENCES profiles(id),
    additional_crew JSONB DEFAULT '[]', -- Array of crew member objects
    
    -- Maintenance and certification
    last_maintenance_date DATE,
    next_maintenance_date DATE,
    certification_expiry DATE,
    
    -- Operational details
    fuel_level INTEGER CHECK (fuel_level >= 0 AND fuel_level <= 100),
    odometer_reading INTEGER,
    is_active BOOLEAN DEFAULT TRUE,
    
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Hospitals and healthcare facilities
CREATE TABLE IF NOT EXISTS hospitals (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Basic information
    name TEXT NOT NULL,
    hospital_type TEXT CHECK (hospital_type IN (
        'general', 'specialty', 'emergency', 'trauma_center', 'clinic', 'urgent_care'
    )),
    
    -- Location
    address TEXT NOT NULL,
    city TEXT NOT NULL,
    state TEXT NOT NULL,
    zip_code TEXT NOT NULL,
    latitude NUMERIC(10,8),
    longitude NUMERIC(11,8),
    
    -- Contact information
    phone TEXT NOT NULL,
    emergency_phone TEXT,
    email TEXT,
    website TEXT,
    
    -- Capabilities
    trauma_level TEXT CHECK (trauma_level IN ('I', 'II', 'III', 'IV', 'none')),
    has_emergency_room BOOLEAN DEFAULT TRUE,
    has_icu BOOLEAN DEFAULT FALSE,
    has_surgery BOOLEAN DEFAULT FALSE,
    has_cardiac_cath BOOLEAN DEFAULT FALSE,
    has_stroke_center BOOLEAN DEFAULT FALSE,
    has_burn_center BOOLEAN DEFAULT FALSE,
    
    -- Capacity
    total_beds INTEGER,
    available_beds INTEGER,
    er_beds INTEGER,
    icu_beds INTEGER,
    
    -- Status
    accepts_ambulances BOOLEAN DEFAULT TRUE,
    current_status TEXT DEFAULT 'open' CHECK (current_status IN ('open', 'closed', 'limited', 'diversion')),
    
    -- Operating hours
    operates_24_7 BOOLEAN DEFAULT TRUE,
    operating_hours JSONB, -- Structured hours if not 24/7
    
    -- Network and affiliations
    network TEXT,
    affiliations TEXT[],
    
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Ambulance dispatch history
CREATE TABLE IF NOT EXISTS ambulance_dispatches (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    incident_id UUID REFERENCES emergency_incidents(id) ON DELETE CASCADE NOT NULL,
    ambulance_id UUID REFERENCES ambulances(id) ON DELETE CASCADE NOT NULL,
    hospital_id UUID REFERENCES hospitals(id) ON DELETE SET NULL,
    
    -- Dispatch details
    dispatched_at TIMESTAMPTZ DEFAULT NOW(),
    estimated_arrival_minutes INTEGER,
    actual_arrival_minutes INTEGER,
    
    -- Location at dispatch
    dispatch_latitude NUMERIC(10,8),
    dispatch_longitude NUMERIC(11,8),
    distance_km NUMERIC(8,2),
    
    -- Outcome
    response_successful BOOLEAN,
    cancellation_reason TEXT,
    
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Generate unique incident numbers
CREATE SEQUENCE IF NOT EXISTS incident_number_seq START 1000;

-- Function to generate incident number
CREATE OR REPLACE FUNCTION generate_incident_number()
RETURNS TEXT AS $$
BEGIN
    RETURN 'EM' || LPAD(nextval('incident_number_seq')::TEXT, 8, '0');
END;
$$ LANGUAGE plpgsql;

-- Trigger to auto-generate incident number
CREATE OR REPLACE FUNCTION set_incident_number()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.incident_number IS NULL OR NEW.incident_number = '' THEN
        NEW.incident_number = generate_incident_number();
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER emergency_incidents_set_incident_number
    BEFORE INSERT ON emergency_incidents
    FOR EACH ROW
    EXECUTE FUNCTION set_incident_number();

-- Create indexes
CREATE INDEX IF NOT EXISTS idx_emergency_incidents_location ON emergency_incidents USING gist(ll_to_earth(latitude, longitude));
CREATE INDEX IF NOT EXISTS idx_emergency_incidents_status ON emergency_incidents(status);
CREATE INDEX IF NOT EXISTS idx_emergency_incidents_emergency_type ON emergency_incidents(emergency_type);
CREATE INDEX IF NOT EXISTS idx_emergency_incidents_reported_at ON emergency_incidents(reported_at);
CREATE INDEX IF NOT EXISTS idx_emergency_incidents_patient_id ON emergency_incidents(patient_id);

CREATE INDEX IF NOT EXISTS idx_ambulances_status ON ambulances(status);
CREATE INDEX IF NOT EXISTS idx_ambulances_location ON ambulances USING gist(ll_to_earth(current_latitude, current_longitude));
CREATE INDEX IF NOT EXISTS idx_ambulances_vehicle_number ON ambulances(vehicle_number);
CREATE INDEX IF NOT EXISTS idx_ambulances_is_active ON ambulances(is_active);

CREATE INDEX IF NOT EXISTS idx_hospitals_location ON hospitals USING gist(ll_to_earth(latitude, longitude));
CREATE INDEX IF NOT EXISTS idx_hospitals_hospital_type ON hospitals(hospital_type);
CREATE INDEX IF NOT EXISTS idx_hospitals_trauma_level ON hospitals(trauma_level);
CREATE INDEX IF NOT EXISTS idx_hospitals_current_status ON hospitals(current_status);
CREATE INDEX IF NOT EXISTS idx_hospitals_accepts_ambulances ON hospitals(accepts_ambulances);

CREATE INDEX IF NOT EXISTS idx_ambulance_dispatches_incident_id ON ambulance_dispatches(incident_id);
CREATE INDEX IF NOT EXISTS idx_ambulance_dispatches_ambulance_id ON ambulance_dispatches(ambulance_id);

-- Updated at triggers
CREATE TRIGGER update_emergency_incidents_updated_at 
    BEFORE UPDATE ON emergency_incidents 
    FOR EACH ROW 
    EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_ambulances_updated_at 
    BEFORE UPDATE ON ambulances 
    FOR EACH ROW 
    EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_hospitals_updated_at 
    BEFORE UPDATE ON hospitals 
    FOR EACH ROW 
    EXECUTE FUNCTION update_updated_at_column();

-- Enable RLS
ALTER TABLE emergency_incidents ENABLE ROW LEVEL SECURITY;
ALTER TABLE ambulances ENABLE ROW LEVEL SECURITY;
ALTER TABLE hospitals ENABLE ROW LEVEL SECURITY;
ALTER TABLE ambulance_dispatches ENABLE ROW LEVEL SECURITY;

-- RLS Policies
CREATE POLICY "Users can view own emergency incidents" ON emergency_incidents
    FOR SELECT USING (
        auth.uid() = patient_id 
        OR auth.uid() = reported_by
    );

CREATE POLICY "Emergency services can view all incidents" ON emergency_incidents
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM profiles 
            WHERE id = auth.uid() AND role IN ('admin', 'delivery_partner')
        )
    );

CREATE POLICY "Anyone can report emergencies" ON emergency_incidents
    FOR INSERT WITH CHECK (true);

CREATE POLICY "Everyone can view active hospitals" ON hospitals
    FOR SELECT USING (is_active = true);

CREATE POLICY "Admins can manage hospitals" ON hospitals
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM profiles 
            WHERE id = auth.uid() AND role = 'admin'
        )
    );

CREATE POLICY "Emergency services can view ambulances" ON ambulances
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM profiles 
            WHERE id = auth.uid() AND role IN ('admin', 'delivery_partner')
        )
    );

-- Function to find nearest available ambulances
CREATE OR REPLACE FUNCTION find_nearest_ambulances(
    incident_latitude NUMERIC,
    incident_longitude NUMERIC,
    max_distance_km NUMERIC DEFAULT 50,
    limit_count INTEGER DEFAULT 5
)
RETURNS TABLE (
    ambulance_id UUID,
    vehicle_number TEXT,
    vehicle_type TEXT,
    equipment_level TEXT,
    distance_km NUMERIC,
    estimated_minutes INTEGER,
    current_latitude NUMERIC,
    current_longitude NUMERIC
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        a.id,
        a.vehicle_number,
        a.vehicle_type,
        a.equipment_level,
        ROUND(
            (point(incident_longitude, incident_latitude) <@> point(a.current_longitude, a.current_latitude)) * 1.609344::numeric, 2
        ) as distance_km,
        -- Estimate travel time: 1.5 minutes per km in urban areas
        ROUND((point(incident_longitude, incident_latitude) <@> point(a.current_longitude, a.current_latitude)) * 1.609344 * 1.5)::integer as estimated_minutes,
        a.current_latitude,
        a.current_longitude
    FROM ambulances a
    WHERE a.status = 'available'
    AND a.is_active = true
    AND a.current_latitude IS NOT NULL
    AND a.current_longitude IS NOT NULL
    AND (point(incident_longitude, incident_latitude) <@> point(a.current_longitude, a.current_latitude)) * 1.609344 <= max_distance_km
    ORDER BY point(incident_longitude, incident_latitude) <@> point(a.current_longitude, a.current_latitude)
    LIMIT limit_count;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to find nearest hospitals
CREATE OR REPLACE FUNCTION find_nearest_hospitals(
    patient_latitude NUMERIC,
    patient_longitude NUMERIC,
    max_distance_km NUMERIC DEFAULT 25,
    limit_count INTEGER DEFAULT 10
)
RETURNS TABLE (
    hospital_id UUID,
    name TEXT,
    hospital_type TEXT,
    trauma_level TEXT,
    distance_km NUMERIC,
    phone TEXT,
    has_emergency_room BOOLEAN,
    current_status TEXT,
    available_beds INTEGER
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        h.id,
        h.name,
        h.hospital_type,
        h.trauma_level,
        ROUND(
            (point(patient_longitude, patient_latitude) <@> point(h.longitude, h.latitude)) * 1.609344::numeric, 2
        ) as distance_km,
        h.phone,
        h.has_emergency_room,
        h.current_status,
        h.available_beds
    FROM hospitals h
    WHERE h.is_active = true
    AND h.accepts_ambulances = true
    AND h.current_status IN ('open', 'limited')
    AND h.latitude IS NOT NULL
    AND h.longitude IS NOT NULL
    AND (point(patient_longitude, patient_latitude) <@> point(h.longitude, h.latitude)) * 1.609344 <= max_distance_km
    ORDER BY 
        CASE h.current_status WHEN 'open' THEN 1 WHEN 'limited' THEN 2 END,
        point(patient_longitude, patient_latitude) <@> point(h.longitude, h.latitude)
    LIMIT limit_count;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to dispatch ambulance to incident
CREATE OR REPLACE FUNCTION dispatch_ambulance(
    p_incident_id UUID,
    p_ambulance_id UUID,
    p_hospital_id UUID DEFAULT NULL
)
RETURNS BOOLEAN AS $$
DECLARE
    incident_record RECORD;
    ambulance_record RECORD;
    estimated_minutes INTEGER;
    distance_km NUMERIC;
BEGIN
    -- Get incident details
    SELECT * INTO incident_record
    FROM emergency_incidents
    WHERE id = p_incident_id;
    
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Emergency incident not found';
    END IF;
    
    -- Get ambulance details and lock for update
    SELECT * INTO ambulance_record
    FROM ambulances
    WHERE id = p_ambulance_id
    FOR UPDATE;
    
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Ambulance not found';
    END IF;
    
    -- Check if ambulance is available
    IF ambulance_record.status != 'available' THEN
        RAISE EXCEPTION 'Ambulance is not available: %', ambulance_record.status;
    END IF;
    
    -- Calculate distance and estimated time
    IF ambulance_record.current_latitude IS NOT NULL AND ambulance_record.current_longitude IS NOT NULL THEN
        distance_km := (point(incident_record.longitude, incident_record.latitude) <@> 
                       point(ambulance_record.current_longitude, ambulance_record.current_latitude)) * 1.609344;
        estimated_minutes := ROUND(distance_km * 1.5)::integer; -- 1.5 minutes per km
    ELSE
        distance_km := NULL;
        estimated_minutes := 15; -- Default estimate
    END IF;
    
    -- Update ambulance status
    UPDATE ambulances
    SET 
        status = 'dispatched',
        current_incident_id = p_incident_id,
        updated_at = NOW()
    WHERE id = p_ambulance_id;
    
    -- Update incident status
    UPDATE emergency_incidents
    SET 
        status = 'dispatched',
        assigned_ambulance_id = p_ambulance_id,
        assigned_hospital_id = p_hospital_id,
        dispatched_at = NOW(),
        updated_at = NOW()
    WHERE id = p_incident_id;
    
    -- Record dispatch
    INSERT INTO ambulance_dispatches (
        incident_id,
        ambulance_id,
        hospital_id,
        estimated_arrival_minutes,
        dispatch_latitude,
        dispatch_longitude,
        distance_km
    ) VALUES (
        p_incident_id,
        p_ambulance_id,
        p_hospital_id,
        estimated_minutes,
        ambulance_record.current_latitude,
        ambulance_record.current_longitude,
        distance_km
    );
    
    RETURN TRUE;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

COMMENT ON TABLE emergency_incidents IS 'Emergency incidents with location tracking and response coordination';
COMMENT ON TABLE ambulances IS 'Ambulance fleet management with real-time location and status tracking';
COMMENT ON TABLE hospitals IS 'Healthcare facilities with capabilities and capacity information';
COMMENT ON FUNCTION find_nearest_ambulances IS 'Find available ambulances near an emergency location';
COMMENT ON FUNCTION find_nearest_hospitals IS 'Find hospitals near a patient location with capacity information';