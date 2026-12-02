-- Migration 007: Create orders and order_items tables
-- Manages pharmacy orders with inventory integration

CREATE TABLE IF NOT EXISTS orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Customer information
    customer_id UUID REFERENCES profiles(id) ON DELETE CASCADE NOT NULL,
    
    -- Order details
    order_number TEXT UNIQUE NOT NULL,
    status TEXT DEFAULT 'pending' CHECK (status IN (
        'pending', 'confirmed', 'packed', 'out_for_delivery', 'delivered', 'cancelled', 'returned'
    )),
    
    -- Delivery information
    delivery_address TEXT NOT NULL,
    delivery_city TEXT NOT NULL,
    delivery_state TEXT NOT NULL,
    delivery_zip_code TEXT NOT NULL,
    delivery_phone TEXT,
    delivery_instructions TEXT,
    
    -- Prescription requirement
    requires_prescription BOOLEAN DEFAULT FALSE,
    prescription_id UUID, -- Reference to prescription if required
    prescription_verified BOOLEAN DEFAULT FALSE,
    
    -- Financial details
    subtotal NUMERIC(10,2) NOT NULL DEFAULT 0 CHECK (subtotal >= 0),
    delivery_fee NUMERIC(10,2) NOT NULL DEFAULT 0 CHECK (delivery_fee >= 0),
    tax_amount NUMERIC(10,2) NOT NULL DEFAULT 0 CHECK (tax_amount >= 0),
    discount_amount NUMERIC(10,2) DEFAULT 0 CHECK (discount_amount >= 0),
    total_amount NUMERIC(10,2) NOT NULL DEFAULT 0 CHECK (total_amount >= 0),
    
    -- Payment information
    payment_method TEXT CHECK (payment_method IN ('card', 'upi', 'cod', 'wallet')),
    payment_status TEXT DEFAULT 'pending' CHECK (payment_status IN ('pending', 'paid', 'failed', 'refunded')),
    payment_id TEXT,
    payment_gateway_response JSONB,
    
    -- Fulfillment details
    packed_at TIMESTAMPTZ,
    packed_by UUID REFERENCES profiles(id),
    shipped_at TIMESTAMPTZ,
    delivered_at TIMESTAMPTZ,
    delivery_partner_id UUID REFERENCES profiles(id),
    tracking_number TEXT,
    
    -- Cancellation details
    cancelled_at TIMESTAMPTZ,
    cancelled_by UUID REFERENCES profiles(id),
    cancellation_reason TEXT,
    
    -- Estimated and actual delivery times
    estimated_delivery_date DATE,
    estimated_delivery_time TIME,
    
    -- Order metadata
    notes TEXT,
    
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Order items (medicines in each order)
CREATE TABLE IF NOT EXISTS order_items (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    order_id UUID REFERENCES orders(id) ON DELETE CASCADE NOT NULL,
    medicine_id UUID REFERENCES medicines(id) ON DELETE CASCADE NOT NULL,
    
    -- Item details at time of order (snapshot for price stability)
    medicine_name TEXT NOT NULL,
    medicine_generic_name TEXT,
    unit_price NUMERIC(10,2) NOT NULL CHECK (unit_price >= 0),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    total_price NUMERIC(10,2) NOT NULL CHECK (total_price >= 0),
    
    -- Prescription requirement for this item
    requires_prescription BOOLEAN DEFAULT FALSE,
    
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Ensure customer_id references a patient (only patients can place orders)
ALTER TABLE orders ADD CONSTRAINT orders_customer_check 
CHECK (
    (SELECT role FROM profiles WHERE id = customer_id) = 'patient'
);

-- Generate unique order numbers
CREATE SEQUENCE IF NOT EXISTS order_number_seq START 1000;

-- Function to generate order number
CREATE OR REPLACE FUNCTION generate_order_number()
RETURNS TEXT AS $$
BEGIN
    RETURN 'MD' || LPAD(nextval('order_number_seq')::TEXT, 8, '0');
END;
$$ LANGUAGE plpgsql;

-- Trigger to auto-generate order number
CREATE OR REPLACE FUNCTION set_order_number()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.order_number IS NULL OR NEW.order_number = '' THEN
        NEW.order_number = generate_order_number();
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER orders_set_order_number
    BEFORE INSERT ON orders
    FOR EACH ROW
    EXECUTE FUNCTION set_order_number();

-- Create indexes
CREATE INDEX IF NOT EXISTS idx_orders_customer_id ON orders(customer_id);
CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);
CREATE INDEX IF NOT EXISTS idx_orders_order_number ON orders(order_number);
CREATE INDEX IF NOT EXISTS idx_orders_created_at ON orders(created_at);
CREATE INDEX IF NOT EXISTS idx_orders_delivery_partner_id ON orders(delivery_partner_id);
CREATE INDEX IF NOT EXISTS idx_orders_payment_status ON orders(payment_status);
CREATE INDEX IF NOT EXISTS idx_orders_estimated_delivery ON orders(estimated_delivery_date);

CREATE INDEX IF NOT EXISTS idx_order_items_order_id ON order_items(order_id);
CREATE INDEX IF NOT EXISTS idx_order_items_medicine_id ON order_items(medicine_id);

-- Updated at trigger
CREATE TRIGGER update_orders_updated_at 
    BEFORE UPDATE ON orders 
    FOR EACH ROW 
    EXECUTE FUNCTION update_updated_at_column();

-- Enable RLS
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE order_items ENABLE ROW LEVEL SECURITY;

-- RLS Policies for orders
CREATE POLICY "Customers can view own orders" ON orders
    FOR SELECT USING (auth.uid() = customer_id);

CREATE POLICY "Customers can create orders" ON orders
    FOR INSERT WITH CHECK (auth.uid() = customer_id);

CREATE POLICY "Customers can update own pending orders" ON orders
    FOR UPDATE USING (
        auth.uid() = customer_id 
        AND status = 'pending'
    );

CREATE POLICY "Delivery partners can view assigned orders" ON orders
    FOR SELECT USING (auth.uid() = delivery_partner_id);

CREATE POLICY "Delivery partners can update assigned orders" ON orders
    FOR UPDATE USING (
        auth.uid() = delivery_partner_id 
        AND status IN ('packed', 'out_for_delivery')
    );

CREATE POLICY "Admins can manage all orders" ON orders
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM profiles 
            WHERE id = auth.uid() AND role = 'admin'
        )
    );

-- RLS Policies for order_items
CREATE POLICY "Order items inherit order permissions" ON order_items
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM orders o
            WHERE o.id = order_items.order_id
            AND (
                o.customer_id = auth.uid()
                OR o.delivery_partner_id = auth.uid()
                OR EXISTS (
                    SELECT 1 FROM profiles p
                    WHERE p.id = auth.uid() AND p.role = 'admin'
                )
            )
        )
    );

-- Function to create order with items and inventory reservation
CREATE OR REPLACE FUNCTION create_order_with_items(
    p_customer_id UUID,
    p_delivery_address TEXT,
    p_delivery_city TEXT,
    p_delivery_state TEXT,
    p_delivery_zip_code TEXT,
    p_delivery_phone TEXT DEFAULT NULL,
    p_items JSONB, -- [{"medicine_id": "uuid", "quantity": 5}, ...]
    p_payment_method TEXT DEFAULT 'cod'
)
RETURNS UUID AS $$
DECLARE
    order_id UUID;
    item RECORD;
    medicine_record RECORD;
    order_subtotal NUMERIC(10,2) := 0;
    order_total NUMERIC(10,2) := 0;
    requires_prescription BOOLEAN := FALSE;
    delivery_fee NUMERIC(10,2) := 50; -- Fixed delivery fee for now
    tax_rate NUMERIC(5,4) := 0.12; -- 12% tax
    tax_amount NUMERIC(10,2);
    medicine_quantities JSONB;
BEGIN
    -- Validate items and check prescription requirements
    medicine_quantities := '[]'::jsonb;
    
    FOR item IN SELECT * FROM jsonb_to_recordset(p_items) AS x(medicine_id UUID, quantity INTEGER)
    LOOP
        SELECT * INTO medicine_record
        FROM medicines 
        WHERE id = item.medicine_id AND is_active = true;
        
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Medicine not found or inactive: %', item.medicine_id;
        END IF;
        
        -- Check stock availability
        IF medicine_record.stock_qty < item.quantity THEN
            RAISE EXCEPTION 'Insufficient stock for %. Available: %, Requested: %', 
                medicine_record.name, medicine_record.stock_qty, item.quantity;
        END IF;
        
        -- Check prescription requirement
        IF medicine_record.requires_prescription THEN
            requires_prescription := TRUE;
        END IF;
        
        -- Calculate subtotal
        order_subtotal := order_subtotal + (medicine_record.price * item.quantity);
        
        -- Build medicine quantities for inventory reservation
        medicine_quantities := medicine_quantities || jsonb_build_object(
            'medicine_id', item.medicine_id,
            'quantity', item.quantity
        );
    END LOOP;
    
    -- Calculate tax and total
    tax_amount := order_subtotal * tax_rate;
    order_total := order_subtotal + delivery_fee + tax_amount;
    
    -- Create the order
    INSERT INTO orders (
        customer_id,
        delivery_address,
        delivery_city,
        delivery_state,
        delivery_zip_code,
        delivery_phone,
        requires_prescription,
        subtotal,
        delivery_fee,
        tax_amount,
        total_amount,
        payment_method,
        estimated_delivery_date
    ) VALUES (
        p_customer_id,
        p_delivery_address,
        p_delivery_city,
        p_delivery_state,
        p_delivery_zip_code,
        p_delivery_phone,
        requires_prescription,
        order_subtotal,
        delivery_fee,
        tax_amount,
        order_total,
        p_payment_method,
        CURRENT_DATE + INTERVAL '3 days'
    ) RETURNING id INTO order_id;
    
    -- Create order items
    FOR item IN SELECT * FROM jsonb_to_recordset(p_items) AS x(medicine_id UUID, quantity INTEGER)
    LOOP
        SELECT * INTO medicine_record
        FROM medicines 
        WHERE id = item.medicine_id;
        
        INSERT INTO order_items (
            order_id,
            medicine_id,
            medicine_name,
            medicine_generic_name,
            unit_price,
            quantity,
            total_price,
            requires_prescription
        ) VALUES (
            order_id,
            item.medicine_id,
            medicine_record.name,
            medicine_record.generic_name,
            medicine_record.price,
            item.quantity,
            medicine_record.price * item.quantity,
            medicine_record.requires_prescription
        );
    END LOOP;
    
    -- Reserve stock for all medicines
    PERFORM reserve_medicine_stock(
        medicine_quantities,
        order_id,
        p_customer_id
    );
    
    -- Update order status to confirmed
    UPDATE orders 
    SET status = 'confirmed'
    WHERE id = order_id;
    
    RETURN order_id;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to cancel order and restore stock
CREATE OR REPLACE FUNCTION cancel_order(
    p_order_id UUID,
    p_cancelled_by UUID,
    p_cancellation_reason TEXT DEFAULT NULL
)
RETURNS BOOLEAN AS $$
DECLARE
    order_record RECORD;
    medicine_quantities JSONB;
BEGIN
    -- Get order details
    SELECT * INTO order_record
    FROM orders
    WHERE id = p_order_id
    FOR UPDATE;
    
    IF NOT FOUND THEN
        RETURN FALSE;
    END IF;
    
    -- Check if order can be cancelled
    IF order_record.status NOT IN ('pending', 'confirmed', 'packed') THEN
        RAISE EXCEPTION 'Order cannot be cancelled in current status: %', order_record.status;
    END IF;
    
    -- Build medicine quantities for stock restoration
    SELECT jsonb_agg(
        jsonb_build_object(
            'medicine_id', oi.medicine_id,
            'quantity', oi.quantity
        )
    ) INTO medicine_quantities
    FROM order_items oi
    WHERE oi.order_id = p_order_id;
    
    -- Restore stock
    IF medicine_quantities IS NOT NULL THEN
        PERFORM restore_medicine_stock(
            medicine_quantities,
            p_order_id,
            p_cancelled_by
        );
    END IF;
    
    -- Update order status
    UPDATE orders
    SET 
        status = 'cancelled',
        cancelled_at = NOW(),
        cancelled_by = p_cancelled_by,
        cancellation_reason = p_cancellation_reason,
        updated_at = NOW()
    WHERE id = p_order_id;
    
    RETURN TRUE;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to update order status
CREATE OR REPLACE FUNCTION update_order_status(
    p_order_id UUID,
    p_new_status TEXT,
    p_updated_by UUID DEFAULT NULL,
    p_tracking_number TEXT DEFAULT NULL
)
RETURNS BOOLEAN AS $$
DECLARE
    current_status TEXT;
BEGIN
    -- Get current status
    SELECT status INTO current_status
    FROM orders
    WHERE id = p_order_id;
    
    IF NOT FOUND THEN
        RETURN FALSE;
    END IF;
    
    -- Update based on new status
    CASE p_new_status
        WHEN 'packed' THEN
            UPDATE orders
            SET 
                status = p_new_status,
                packed_at = NOW(),
                packed_by = p_updated_by,
                updated_at = NOW()
            WHERE id = p_order_id;
            
        WHEN 'out_for_delivery' THEN
            UPDATE orders
            SET 
                status = p_new_status,
                shipped_at = NOW(),
                delivery_partner_id = p_updated_by,
                tracking_number = p_tracking_number,
                updated_at = NOW()
            WHERE id = p_order_id;
            
        WHEN 'delivered' THEN
            UPDATE orders
            SET 
                status = p_new_status,
                delivered_at = NOW(),
                updated_at = NOW()
            WHERE id = p_order_id;
            
        ELSE
            UPDATE orders
            SET 
                status = p_new_status,
                updated_at = NOW()
            WHERE id = p_order_id;
    END CASE;
    
    RETURN TRUE;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

COMMENT ON TABLE orders IS 'Pharmacy orders with inventory integration and fulfillment tracking';
COMMENT ON TABLE order_items IS 'Individual medicine items within orders with price snapshots';
COMMENT ON FUNCTION create_order_with_items IS 'Create order with atomic inventory reservation';
COMMENT ON FUNCTION cancel_order IS 'Cancel order and restore reserved stock';