-- Migration 010: Create notifications and system tables

-- Notifications for users
CREATE TABLE IF NOT EXISTS notifications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Recipient
    user_id UUID REFERENCES profiles(id) ON DELETE CASCADE NOT NULL,
    
    -- Notification details
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    notification_type TEXT NOT NULL CHECK (notification_type IN (
        'appointment_reminder', 'appointment_confirmed', 'appointment_cancelled',
        'prescription_ready', 'order_update', 'payment_due', 'payment_confirmed',
        'lab_results_ready', 'follow_up_due', 'medication_reminder',
        'low_stock_alert', 'system_maintenance', 'emergency_alert', 'other'
    )),
    
    -- Notification priority and urgency
    priority TEXT DEFAULT 'medium' CHECK (priority IN ('low', 'medium', 'high', 'urgent')),
    
    -- Related entities (optional references)
    related_appointment_id UUID REFERENCES appointments(id) ON DELETE SET NULL,
    related_order_id UUID REFERENCES orders(id) ON DELETE SET NULL,
    related_prescription_id UUID REFERENCES prescriptions(id) ON DELETE SET NULL,
    
    -- Notification status
    is_read BOOLEAN DEFAULT FALSE,
    read_at TIMESTAMPTZ,
    
    -- Delivery channels
    send_push BOOLEAN DEFAULT TRUE,
    send_email BOOLEAN DEFAULT FALSE,
    send_sms BOOLEAN DEFAULT FALSE,
    
    -- Delivery status
    push_sent BOOLEAN DEFAULT FALSE,
    push_sent_at TIMESTAMPTZ,
    email_sent BOOLEAN DEFAULT FALSE,
    email_sent_at TIMESTAMPTZ,
    sms_sent BOOLEAN DEFAULT FALSE,
    sms_sent_at TIMESTAMPTZ,
    
    -- Scheduling
    scheduled_for TIMESTAMPTZ, -- For future delivery
    expires_at TIMESTAMPTZ, -- Auto-expire notifications
    
    -- Metadata
    metadata JSONB DEFAULT '{}', -- Additional notification data
    
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- System configuration and settings
CREATE TABLE IF NOT EXISTS system_settings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Setting identification
    setting_key TEXT UNIQUE NOT NULL,
    setting_value JSONB NOT NULL,
    setting_type TEXT NOT NULL CHECK (setting_type IN (
        'string', 'number', 'boolean', 'json', 'array'
    )),
    
    -- Setting metadata
    category TEXT NOT NULL, -- e.g., 'notifications', 'payments', 'scheduling'
    description TEXT,
    is_public BOOLEAN DEFAULT FALSE, -- Whether setting is visible to non-admins
    
    -- Validation
    validation_rules JSONB, -- JSON schema for value validation
    
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- User notification preferences
CREATE TABLE IF NOT EXISTS notification_preferences (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES profiles(id) ON DELETE CASCADE UNIQUE NOT NULL,
    
    -- Global preferences
    notifications_enabled BOOLEAN DEFAULT TRUE,
    
    -- Channel preferences
    email_notifications BOOLEAN DEFAULT TRUE,
    push_notifications BOOLEAN DEFAULT TRUE,
    sms_notifications BOOLEAN DEFAULT FALSE,
    
    -- Notification type preferences
    appointment_reminders BOOLEAN DEFAULT TRUE,
    appointment_updates BOOLEAN DEFAULT TRUE,
    prescription_notifications BOOLEAN DEFAULT TRUE,
    order_notifications BOOLEAN DEFAULT TRUE,
    payment_notifications BOOLEAN DEFAULT TRUE,
    marketing_notifications BOOLEAN DEFAULT FALSE,
    
    -- Timing preferences
    reminder_hours_before INTEGER DEFAULT 24 CHECK (reminder_hours_before > 0),
    quiet_hours_start TIME DEFAULT '22:00',
    quiet_hours_end TIME DEFAULT '08:00',
    timezone TEXT DEFAULT 'UTC',
    
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Scheduled jobs tracking
CREATE TABLE IF NOT EXISTS scheduled_jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Job identification
    job_name TEXT NOT NULL,
    job_type TEXT NOT NULL CHECK (job_type IN (
        'appointment_reminder', 'low_stock_check', 'prescription_expiry_check',
        'order_status_update', 'system_cleanup', 'data_backup', 'other'
    )),
    
    -- Job scheduling
    schedule_expression TEXT, -- Cron expression
    next_run TIMESTAMPTZ,
    last_run TIMESTAMPTZ,
    
    -- Job status
    is_active BOOLEAN DEFAULT TRUE,
    is_running BOOLEAN DEFAULT FALSE,
    
    -- Job configuration
    job_config JSONB DEFAULT '{}',
    
    -- Execution tracking
    total_runs INTEGER DEFAULT 0,
    successful_runs INTEGER DEFAULT 0,
    failed_runs INTEGER DEFAULT 0,
    last_error TEXT,
    last_duration_seconds INTEGER,
    
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Create indexes
CREATE INDEX IF NOT EXISTS idx_notifications_user_id ON notifications(user_id);
CREATE INDEX IF NOT EXISTS idx_notifications_notification_type ON notifications(notification_type);
CREATE INDEX IF NOT EXISTS idx_notifications_is_read ON notifications(is_read);
CREATE INDEX IF NOT EXISTS idx_notifications_priority ON notifications(priority);
CREATE INDEX IF NOT EXISTS idx_notifications_scheduled_for ON notifications(scheduled_for) WHERE scheduled_for IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_notifications_expires_at ON notifications(expires_at) WHERE expires_at IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_notifications_created_at ON notifications(created_at);

-- Composite index for user's unread notifications
CREATE INDEX IF NOT EXISTS idx_notifications_user_unread ON notifications(user_id, is_read, created_at DESC) 
WHERE is_read = false;

CREATE INDEX IF NOT EXISTS idx_system_settings_category ON system_settings(category);
CREATE INDEX IF NOT EXISTS idx_system_settings_setting_key ON system_settings(setting_key);

CREATE INDEX IF NOT EXISTS idx_notification_preferences_user_id ON notification_preferences(user_id);

CREATE INDEX IF NOT EXISTS idx_scheduled_jobs_job_type ON scheduled_jobs(job_type);
CREATE INDEX IF NOT EXISTS idx_scheduled_jobs_next_run ON scheduled_jobs(next_run) WHERE is_active = true;
CREATE INDEX IF NOT EXISTS idx_scheduled_jobs_is_running ON scheduled_jobs(is_running);

-- Updated at triggers
CREATE TRIGGER update_notifications_updated_at 
    BEFORE UPDATE ON notifications 
    FOR EACH ROW 
    EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_system_settings_updated_at 
    BEFORE UPDATE ON system_settings 
    FOR EACH ROW 
    EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_notification_preferences_updated_at 
    BEFORE UPDATE ON notification_preferences 
    FOR EACH ROW 
    EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_scheduled_jobs_updated_at 
    BEFORE UPDATE ON scheduled_jobs 
    FOR EACH ROW 
    EXECUTE FUNCTION update_updated_at_column();

-- Enable RLS
ALTER TABLE notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE system_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE notification_preferences ENABLE ROW LEVEL SECURITY;
ALTER TABLE scheduled_jobs ENABLE ROW LEVEL SECURITY;

-- RLS Policies for notifications
CREATE POLICY "Users can view own notifications" ON notifications
    FOR SELECT USING (auth.uid() = user_id);

CREATE POLICY "Users can update own notifications" ON notifications
    FOR UPDATE USING (auth.uid() = user_id);

CREATE POLICY "System can create notifications" ON notifications
    FOR INSERT WITH CHECK (true); -- Controlled by application logic

CREATE POLICY "Admins can view all notifications" ON notifications
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM profiles 
            WHERE id = auth.uid() AND role = 'admin'
        )
    );

-- RLS Policies for system_settings
CREATE POLICY "Everyone can view public settings" ON system_settings
    FOR SELECT USING (is_public = true);

CREATE POLICY "Admins can manage all settings" ON system_settings
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM profiles 
            WHERE id = auth.uid() AND role = 'admin'
        )
    );

-- RLS Policies for notification_preferences
CREATE POLICY "Users can manage own preferences" ON notification_preferences
    FOR ALL USING (auth.uid() = user_id);

-- RLS Policies for scheduled_jobs
CREATE POLICY "Admins can view scheduled jobs" ON scheduled_jobs
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM profiles 
            WHERE id = auth.uid() AND role = 'admin'
        )
    );

-- Function to create notification with preferences check
CREATE OR REPLACE FUNCTION create_notification(
    p_user_id UUID,
    p_title TEXT,
    p_message TEXT,
    p_notification_type TEXT,
    p_priority TEXT DEFAULT 'medium',
    p_related_appointment_id UUID DEFAULT NULL,
    p_related_order_id UUID DEFAULT NULL,
    p_related_prescription_id UUID DEFAULT NULL,
    p_scheduled_for TIMESTAMPTZ DEFAULT NULL,
    p_metadata JSONB DEFAULT '{}'
)
RETURNS UUID AS $$
DECLARE
    notification_id UUID;
    user_preferences RECORD;
    send_email BOOLEAN := FALSE;
    send_push BOOLEAN := FALSE;
    send_sms BOOLEAN := FALSE;
BEGIN
    -- Get user notification preferences
    SELECT * INTO user_preferences
    FROM notification_preferences
    WHERE user_id = p_user_id;
    
    -- If no preferences exist, create default preferences
    IF NOT FOUND THEN
        INSERT INTO notification_preferences (user_id)
        VALUES (p_user_id);
        
        -- Set default delivery methods
        send_push := TRUE;
        send_email := FALSE;
    ELSE
        -- Check if notifications are enabled for this user
        IF NOT user_preferences.notifications_enabled THEN
            RETURN NULL; -- Don't create notification if disabled
        END IF;
        
        -- Determine delivery methods based on preferences and notification type
        send_push := user_preferences.push_notifications;
        send_email := user_preferences.email_notifications;
        send_sms := user_preferences.sms_notifications;
        
        -- Check specific type preferences
        CASE p_notification_type
            WHEN 'appointment_reminder', 'appointment_confirmed', 'appointment_cancelled' THEN
                IF NOT user_preferences.appointment_reminders THEN
                    RETURN NULL;
                END IF;
            WHEN 'prescription_ready' THEN
                IF NOT user_preferences.prescription_notifications THEN
                    RETURN NULL;
                END IF;
            WHEN 'order_update' THEN
                IF NOT user_preferences.order_notifications THEN
                    RETURN NULL;
                END IF;
            WHEN 'payment_due', 'payment_confirmed' THEN
                IF NOT user_preferences.payment_notifications THEN
                    RETURN NULL;
                END IF;
        END CASE;
    END IF;
    
    -- Create the notification
    INSERT INTO notifications (
        user_id,
        title,
        message,
        notification_type,
        priority,
        related_appointment_id,
        related_order_id,
        related_prescription_id,
        send_push,
        send_email,
        send_sms,
        scheduled_for,
        metadata
    ) VALUES (
        p_user_id,
        p_title,
        p_message,
        p_notification_type,
        p_priority,
        p_related_appointment_id,
        p_related_order_id,
        p_related_prescription_id,
        send_push,
        send_email,
        send_sms,
        p_scheduled_for,
        p_metadata
    ) RETURNING id INTO notification_id;
    
    RETURN notification_id;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to mark notification as read
CREATE OR REPLACE FUNCTION mark_notification_read(
    p_notification_id UUID,
    p_user_id UUID
)
RETURNS BOOLEAN AS $$
BEGIN
    UPDATE notifications
    SET 
        is_read = TRUE,
        read_at = NOW(),
        updated_at = NOW()
    WHERE id = p_notification_id
    AND user_id = p_user_id
    AND is_read = FALSE;
    
    RETURN FOUND;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Function to clean up expired notifications
CREATE OR REPLACE FUNCTION cleanup_expired_notifications()
RETURNS INTEGER AS $$
DECLARE
    deleted_count INTEGER;
BEGIN
    -- Delete expired notifications
    WITH deleted AS (
        DELETE FROM notifications
        WHERE expires_at IS NOT NULL 
        AND expires_at < NOW()
        RETURNING id
    )
    SELECT COUNT(*) INTO deleted_count FROM deleted;
    
    -- Also delete old read notifications (older than 30 days)
    WITH deleted_old AS (
        DELETE FROM notifications
        WHERE is_read = TRUE
        AND read_at < NOW() - INTERVAL '30 days'
        RETURNING id
    )
    SELECT deleted_count + COUNT(*) INTO deleted_count FROM deleted_old;
    
    RETURN deleted_count;
END;
$$ LANGUAGE plpgsql;

-- Function to get pending scheduled notifications
CREATE OR REPLACE FUNCTION get_pending_notifications()
RETURNS TABLE (
    notification_id UUID,
    user_id UUID,
    title TEXT,
    message TEXT,
    notification_type TEXT,
    priority TEXT,
    send_push BOOLEAN,
    send_email BOOLEAN,
    send_sms BOOLEAN
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        n.id,
        n.user_id,
        n.title,
        n.message,
        n.notification_type,
        n.priority,
        n.send_push,
        n.send_email,
        n.send_sms
    FROM notifications n
    WHERE n.scheduled_for IS NOT NULL
    AND n.scheduled_for <= NOW()
    AND (
        (n.send_push = TRUE AND n.push_sent = FALSE) OR
        (n.send_email = TRUE AND n.email_sent = FALSE) OR
        (n.send_sms = TRUE AND n.sms_sent = FALSE)
    )
    ORDER BY n.priority DESC, n.scheduled_for ASC;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Insert default system settings
INSERT INTO system_settings (setting_key, setting_value, setting_type, category, description, is_public)
VALUES 
    ('app_name', '"MediConnect"', 'string', 'general', 'Application name', true),
    ('app_version', '"1.0.0"', 'string', 'general', 'Application version', true),
    ('maintenance_mode', 'false', 'boolean', 'general', 'Enable maintenance mode', false),
    ('max_appointment_days_advance', '30', 'number', 'scheduling', 'Maximum days in advance for appointments', true),
    ('default_consultation_duration', '30', 'number', 'scheduling', 'Default consultation duration in minutes', true),
    ('notification_retention_days', '30', 'number', 'notifications', 'Days to retain read notifications', false),
    ('low_stock_threshold_default', '10', 'number', 'inventory', 'Default low stock threshold', false),
    ('order_processing_hours', '{"start": "09:00", "end": "18:00"}', 'json', 'orders', 'Order processing hours', true)
ON CONFLICT (setting_key) DO NOTHING;

COMMENT ON TABLE notifications IS 'User notifications with multi-channel delivery and scheduling';
COMMENT ON TABLE system_settings IS 'Application-wide configuration settings';
COMMENT ON TABLE notification_preferences IS 'User-specific notification preferences and delivery settings';
COMMENT ON TABLE scheduled_jobs IS 'Background job scheduling and execution tracking';
COMMENT ON FUNCTION create_notification IS 'Create notification respecting user preferences';
COMMENT ON FUNCTION cleanup_expired_notifications IS 'Clean up expired and old read notifications';