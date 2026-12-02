# MediConnect Database Migrations

This directory contains SQL migration files for the MediConnect telehealth platform database.

## Overview

The database schema is designed to support:

- **User Management**: Role-based authentication (patients, doctors, admins, delivery partners)
- **Appointment System**: Doctor availability, booking, and telemedicine integration
- **Pharmacy Operations**: Atomic inventory management with audit trails
- **Emergency Services**: Ambulance dispatch and hospital coordination
- **Medical Records**: Prescriptions, documents, and AI-generated summaries
- **Notifications**: Multi-channel user notifications with preferences

## Migration Files

| File | Description |
|------|-------------|
| `001_create_profiles_table.sql` | User profiles extending Supabase auth with roles |
| `002_create_patient_profiles_table.sql` | Extended patient information and medical history |
| `003_create_doctor_profiles_table.sql` | Doctor credentials, specialties, and verification |
| `004_create_doctor_availability_table.sql` | Appointment slot management |
| `005_create_appointments_table.sql` | Booking system with telemedicine support |
| `006_create_medicines_table.sql` | **CRITICAL**: Atomic inventory management |
| `007_create_orders_table.sql` | Pharmacy orders with inventory integration |
| `008_create_prescriptions_table.sql` | Digital prescriptions and medical records |
| `009_create_emergency_tables.sql` | Emergency dispatch and ambulance management |
| `010_create_notifications_table.sql` | Notification system and job scheduling |

## Key Features

### 🔒 Row Level Security (RLS)
All tables have RLS policies ensuring users can only access their own data or data they're authorized to see.

### 🏥 Atomic Inventory Management
The pharmacy system prevents race conditions and overselling through:
- Row-level locking with `FOR UPDATE`
- Atomic stock operations
- Complete audit trail
- Automatic stock restoration on cancellation

### 📊 Real-time Location Services
Emergency system supports:
- Geospatial queries for nearest ambulances/hospitals
- Distance calculations and ETA estimates
- Real-time status tracking

### 🤖 AI Integration Ready
Schema supports AI-generated content:
- Prescription summaries in plain language
- Medical record summaries
- Follow-up recommendations

## Running Migrations

### Prerequisites
```bash
pip install asyncpg python-dotenv
```

### Environment Setup
Create a `.env` file:
```env
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_SERVICE_ROLE_KEY=your_service_role_key
```

### Execute Migrations
```bash
# Run all pending migrations
python run_migrations.py

# List migration status
python run_migrations.py --list

# Force re-run all migrations (dangerous!)
python run_migrations.py --force
```

### Manual Execution
You can also run migrations manually in your Supabase SQL editor:

1. Copy the contents of each migration file
2. Execute them in order (001, 002, 003, etc.)
3. Verify successful execution

## Database Schema Highlights

### User Roles and Authentication
- Extends Supabase auth.users with role-based profiles
- Automatic profile creation on signup
- Separate tables for patient and doctor extended information

### Appointment Flow
```sql
-- 1. Doctor creates availability slots
INSERT INTO doctor_availability (...);

-- 2. Patient books appointment (atomic slot reservation)
SELECT create_appointment(...);

-- 3. Video consultation with room management
UPDATE appointments SET video_room_id = '...';

-- 4. Doctor completes appointment and creates prescription
SELECT create_prescription_with_medications(...);
```

### Pharmacy Order Flow
```sql
-- 1. Check medicine availability
SELECT * FROM medicines WHERE id IN (...) FOR UPDATE;

-- 2. Create order with atomic stock reservation
SELECT create_order_with_items(...);

-- 3. Order fulfillment updates
SELECT update_order_status('packed');

-- 4. Cancel order (restores stock)
SELECT cancel_order(...);
```

### Emergency Dispatch Flow
```sql
-- 1. Report emergency
INSERT INTO emergency_incidents (...);

-- 2. Find nearest ambulances
SELECT * FROM find_nearest_ambulances(lat, lng);

-- 3. Dispatch ambulance
SELECT dispatch_ambulance(incident_id, ambulance_id);

-- 4. Track progress
UPDATE ambulances SET status = 'en_route';
```

## Critical Implementation Notes

### Inventory Management (⚠️ IMPORTANT)
The inventory system is designed to prevent race conditions:

```sql
-- WRONG: Can cause overselling
SELECT stock_qty FROM medicines WHERE id = ?;
-- ... check in application code ...
UPDATE medicines SET stock_qty = stock_qty - ? WHERE id = ?;

-- RIGHT: Atomic operation with row locking
SELECT update_medicine_stock(medicine_id, -quantity, 'order', order_id);
```

### Prescription Requirements
Orders automatically detect if prescription verification is required:
- Checked at medicine level during order creation
- Blocks fulfillment until prescription is verified
- Integrates with digital prescription system

### Geospatial Queries
Emergency services use PostGIS extensions:
```sql
-- Install required extension (if not available)
CREATE EXTENSION IF NOT EXISTS earthdistance CASCADE;

-- Efficient distance queries with GiST indexes
CREATE INDEX idx_ambulances_location ON ambulances 
USING gist(ll_to_earth(current_latitude, current_longitude));
```

### Notification System
Respects user preferences and supports scheduling:
```sql
-- Create notification (respects user preferences)
SELECT create_notification(
    user_id, 
    'Appointment Reminder',
    'Your appointment is tomorrow at 2 PM',
    'appointment_reminder',
    'medium'
);
```

## Security Considerations

### RLS Policies
- Users can only see their own data
- Doctors can access patient data for their appointments
- Emergency access for critical situations
- Admin oversight capabilities

### Data Validation
- CHECK constraints on all critical fields
- Foreign key relationships maintained
- Enum validation for status fields
- Date/time logical validation

### Audit Trails
- All inventory changes logged
- Appointment status changes tracked
- Emergency response times recorded
- User action timestamps maintained

## Performance Optimization

### Indexes
- Full-text search on medicines, doctors, records
- Geospatial indexes for location queries
- Composite indexes for common query patterns
- Partial indexes on active/available records

### Query Optimization
- Use `FOR UPDATE` for atomic operations
- Leverage partial indexes for filtered queries
- Batch operations where possible
- Connection pooling in application layer

## Testing the Schema

After running migrations, test key functionality:

```sql
-- Test user creation
INSERT INTO auth.users (email) VALUES ('test@example.com');

-- Test appointment booking
SELECT create_appointment(patient_id, doctor_id, slot_id, 'checkup', 'online');

-- Test inventory operations
SELECT reserve_medicine_stock('[{"medicine_id": "uuid", "quantity": 5}]'::jsonb, 'order_id');

-- Test emergency dispatch
SELECT dispatch_ambulance(incident_id, ambulance_id);
```

## Migration Rollback

⚠️ **Warning**: These migrations create production data structures. Rolling back may cause data loss.

If rollback is necessary:
1. Export critical data first
2. Drop tables in reverse order
3. Re-run migrations with corrected schema
4. Import data with appropriate transformations

## Support

For issues with migrations:
1. Check Supabase logs for detailed error messages
2. Verify foreign key relationships and data types
3. Ensure proper permissions for service role key
4. Test individual migration files in isolation

The schema is designed to be robust, scalable, and secure for a production telehealth platform.