-- Migration 006: Create medicines and inventory management tables
-- Critical: Implements atomic inventory operations as specified

-- Medicines catalog table
CREATE TABLE IF NOT EXISTS medicines (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    generic_name TEXT,
    category TEXT NOT NULL CHECK (category IN (
        'analgesics', 'antibiotics', 'antihistamines', 'antacids', 'vitamins',
        'cardiovascular', 'diabetes', 'respiratory', 'dermatology', 'neurological',
        'gastrointestinal', 'hormones', 'immunology', 'oncology', 'other'
    )),
    
    -- Pricing and inventory
    price NUMERIC(10,2) NOT NULL CHECK (price >= 0),
    stock_qty INTEGER NOT NULL DEFAULT 0 CHECK (stock_qty >= 0),
    reorder_threshold INTEGER NOT NULL DEFAULT 10 CHECK (reorder_threshold >= 0),
    
    -- Medicine details
    requires_prescription BOOLEAN DEFAULT FALSE,
    dosage_form TEXT CHECK (dosage_form IN (
        'tablet', 'capsule', 'syrup', 'injection', 'cream', 'ointment', 
        'drops', 'inhaler', 'patch', 'powder', 'other'
    )),
    strength TEXT,
    manufacturer TEXT,
    
    -- Media and supplier
    image_url TEXT,
    supplier_id UUID, -- Could reference a suppliers table
    
    -- Medicine information
    description TEXT,
    side_effects TEXT[],
    contraindications TEXT[],
    storage_instructions TEXT,
    
    -- Status
    is_active BOOLEAN DEFAULT TRUE,
    
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Inventory transactions audit log (CRITICAL - every stock change must be logged)
CREATE TABLE IF NOT EXISTS inventory_transactions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    medicine_id UUID REFERENCES medicines(id) ON DELETE CASCADE NOT NULL,
    
    -- Transaction details
    change_qty INTEGER NOT NULL, -- Positive for stock increase, negative for decrease
    reason TEXT NOT NULL CHECK (reason IN ('order', 'restock', 'cancellation', 'manual_adjustment', 'expired', 'damaged')),
    reference_id UUID, -- Order ID, restock ID, etc.
    reference_type TEXT, -- 'order', 'restock_batch', etc.
    
    -- Audit information
    previous_stock INTEGER NOT NULL,
    new_stock INTEGER NOT NULL,
    created_by UUID REFERENCES profiles(id),
    notes TEXT,
    
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Create indexes for medicines
CREATE INDEX IF NOT EXISTS idx_medicines_name ON medicines USING gin(to_tsvector('english', name));
CREATE INDEX IF NOT EXISTS idx_medicines_generic_name ON medicines USING gin(to_tsvector('english', generic_name));
CREATE INDEX IF NOT EXISTS idx_medicines_category ON medicines(category);
CREATE INDEX IF NOT EXISTS idx_medicines_requires_prescription ON medicines(requires_prescription);
CREATE INDEX IF NOT EXISTS idx_medicines_is_active ON medicines(is_active);
CREATE INDEX IF NOT EXISTS idx_medicines_stock_qty ON medicines(stock_qty);
CREATE INDEX IF NOT EXISTS idx_medicines_low_stock ON medicines(stock_qty, reorder_threshold) WHERE stock_qty <= reorder_threshold;

-- Full-text search index for medicines
CREATE INDEX IF NOT EXISTS idx_medicines_search ON medicines 
USING gin(to_tsvector('english', 
    COALESCE(name, '') || ' ' || 
    COALESCE(generic_name, '') || ' ' ||
    COALESCE(manufacturer, '') || ' ' ||
    COALESCE(description, '')
));

-- Create indexes for inventory_transactions
CREATE INDEX IF NOT EXISTS idx_inventory_transactions_medicine_id ON inventory_transactions(medicine_id);
CREATE INDEX IF NOT EXISTS idx_inventory_transactions_reason ON inventory_transactions(reason);
CREATE INDEX IF NOT EXISTS idx_inventory_transactions_reference_id ON inventory_transactions(reference_id);
CREATE INDEX IF NOT EXISTS idx_inventory_transactions_created_at ON inventory_transactions(created_at);
CREATE INDEX IF NOT EXISTS idx_inventory_transactions_created_by ON inventory_transactions(created_by);

-- Updated at trigger for medicines
CREATE TRIGGER update_medicines_updated_at 
    BEFORE UPDATE ON medicines 
    FOR EACH ROW 
    EXECUTE FUNCTION update_updated_at_column();

-- Enable RLS
ALTER TABLE medicines ENABLE ROW LEVEL SECURITY;
ALTER TABLE inventory_transactions ENABLE ROW LEVEL SECURITY;

-- RLS Policies for medicines
CREATE POLICY "Everyone can view active medicines" ON medicines
    FOR SELECT USING (is_active = true);

CREATE POLICY "Admins can manage medicines" ON medicines
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM profiles 
            WHERE id = auth.uid() AND role = 'admin'
        )
    );

-- RLS Policies for inventory_transactions
CREATE POLICY "Admins can view inventory transactions" ON inventory_transactions
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM profiles 
            WHERE id = auth.uid() AND role = 'admin'
        )
    );

CREATE POLICY "System can insert inventory transactions" ON inventory_transactions
    FOR INSERT WITH CHECK (true); -- Controlled by application logic

-- CRITICAL FUNCTIONS FOR ATOMIC INVENTORY MANAGEMENT

-- Function to atomically update stock (RACE-SAFE)
CREATE OR REPLACE FUNCTION update_medicine_stock(
    p_medicine_id UUID,
    p_change_qty INTEGER,
    p_reason TEXT,
    p_reference_id UUID DEFAULT NULL,
    p_reference_type TEXT DEFAULT NULL,
    p_created_by UUID DEFAULT NULL,
    p_notes TEXT DEFAULT NULL
)
RETURNS BOOLEAN AS $$
DECLARE
    current_stock INTEGER;
    new_stock INTEGER;
    medicine_record RECORD;
BEGIN
    -- Lock the medicine row for update (CRITICAL for race safety)
    SELECT * INTO medicine_record
    FROM medicines 
    WHERE id = p_medicine_id 
    FOR UPDATE;
    
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Medicine not found: %', p_medicine_id;
    END IF;
    
    current_stock := medicine_record.stock_qty;
    new_stock := current_stock + p_change_qty;
    
    -- Prevent negative stock
    IF new_stock < 0 THEN
        RAISE EXCEPTION 'Insufficient stock. Available: %, Requested: %', current_stock, ABS(p_change_qty);
    END IF;
    
    -- Update stock quantity
    UPDATE medicines 
    SET 
        stock_qty = new_stock,
        updated_at = NOW()
    WHERE id = p_medicine_id;
    
    -- Log the transaction (AUDIT TRAIL)
    INSERT INTO inventory_transactions (
        medicine_id,
        change_qty,
        reason,
        reference_id,
        reference_type,
        previous_stock,
        new_stock,
        created_by,
        notes
    ) VALUES (
        p_medicine_id,
        p_change_qty,
        p_reason,
        p_reference_id,
        p_reference_type,
        current_stock,
        new_stock,
        COALESCE(p_created_by, auth.uid()),
        p_notes
    );
    
    RETURN TRUE;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to check and reserve stock for multiple medicines (ORDER PLACEMENT)
CREATE OR REPLACE FUNCTION reserve_medicine_stock(
    p_medicine_quantities JSONB, -- [{"medicine_id": "uuid", "quantity": 5}, ...]
    p_reference_id UUID,
    p_created_by UUID DEFAULT NULL
)
RETURNS BOOLEAN AS $$
DECLARE
    item RECORD;
    medicine_record RECORD;
BEGIN
    -- First pass: Check availability for ALL items (no partial reservations)
    FOR item IN SELECT * FROM jsonb_to_recordset(p_medicine_quantities) AS x(medicine_id UUID, quantity INTEGER)
    LOOP
        SELECT * INTO medicine_record
        FROM medicines 
        WHERE id = item.medicine_id;
        
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Medicine not found: %', item.medicine_id;
        END IF;
        
        IF medicine_record.stock_qty < item.quantity THEN
            RAISE EXCEPTION 'Insufficient stock for %. Available: %, Requested: %', 
                medicine_record.name, medicine_record.stock_qty, item.quantity;
        END IF;
        
        IF NOT medicine_record.is_active THEN
            RAISE EXCEPTION 'Medicine is not active: %', medicine_record.name;
        END IF;
    END LOOP;
    
    -- Second pass: Reserve stock for all items (atomic)
    FOR item IN SELECT * FROM jsonb_to_recordset(p_medicine_quantities) AS x(medicine_id UUID, quantity INTEGER)
    LOOP
        PERFORM update_medicine_stock(
            item.medicine_id,
            -item.quantity, -- Negative for stock decrease
            'order',
            p_reference_id,
            'order',
            p_created_by,
            'Stock reserved for order'
        );
    END LOOP;
    
    RETURN TRUE;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to restore stock (ORDER CANCELLATION)
CREATE OR REPLACE FUNCTION restore_medicine_stock(
    p_medicine_quantities JSONB,
    p_reference_id UUID,
    p_created_by UUID DEFAULT NULL
)
RETURNS BOOLEAN AS $$
DECLARE
    item RECORD;
BEGIN
    FOR item IN SELECT * FROM jsonb_to_recordset(p_medicine_quantities) AS x(medicine_id UUID, quantity INTEGER)
    LOOP
        PERFORM update_medicine_stock(
            item.medicine_id,
            item.quantity, -- Positive for stock increase
            'cancellation',
            p_reference_id,
            'order_cancellation',
            p_created_by,
            'Stock restored from cancelled order'
        );
    END LOOP;
    
    RETURN TRUE;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to get medicines with low stock
CREATE OR REPLACE FUNCTION get_low_stock_medicines()
RETURNS TABLE (
    medicine_id UUID,
    name TEXT,
    generic_name TEXT,
    current_stock INTEGER,
    reorder_threshold INTEGER,
    category TEXT
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        m.id,
        m.name,
        m.generic_name,
        m.stock_qty,
        m.reorder_threshold,
        m.category
    FROM medicines m
    WHERE m.stock_qty <= m.reorder_threshold 
    AND m.is_active = true
    ORDER BY (m.stock_qty::FLOAT / NULLIF(m.reorder_threshold, 0)) ASC;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- View for medicine search with availability
CREATE OR REPLACE VIEW medicines_with_availability AS
SELECT 
    m.*,
    CASE 
        WHEN m.stock_qty > 0 THEN 'in_stock'
        WHEN m.stock_qty = 0 THEN 'out_of_stock'
        ELSE 'unknown'
    END as availability_status,
    CASE
        WHEN m.stock_qty <= m.reorder_threshold THEN true
        ELSE false
    END as low_stock
FROM medicines m
WHERE m.is_active = true;

COMMENT ON TABLE medicines IS 'Medicine catalog with atomic stock management';
COMMENT ON TABLE inventory_transactions IS 'Audit log for all stock changes - never delete from this table';
COMMENT ON FUNCTION update_medicine_stock IS 'Atomically update medicine stock with audit trail';
COMMENT ON FUNCTION reserve_medicine_stock IS 'Reserve stock for multiple medicines in a single transaction';
COMMENT ON FUNCTION restore_medicine_stock IS 'Restore stock when orders are cancelled';