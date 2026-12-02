# MediConnect Care

🏥 MediConnect — Lovable Build Prompt (Copy-Paste Ready)

Paste everything below into Lovable in one go. It's structured so Lovable scaffolds pages first, then wires up the design system, then the backend contract.

1. PROJECT BRIEF (paste first)

Build "MediConnect" — a full-stack telehealth platform connecting patients with doctors.

Core roles: Patient, Doctor, Admin (role-based access).

Core features:
- Auth (email/password + Google OAuth), role-based dashboards
- AI Symptom Checker (GenAI chat-style triage → suggests urgency level + possible conditions + specialist type)
- ML Risk Prediction (diabetes/heart/general risk score from vitals form)
- Doctor Discovery (filter by specialty, location, rating, availability) + Appointment Booking (calendar slots)
- Teleconsultation (video call room, chat, screen share for reports)
- Medicine Store (browse/search meds, cart, checkout, order tracking/delivery status)
- Emergency SOS button (one-tap, pulses, triggers location share + nearest hospital/ambulance)
- Nearby Ambulance/Hospital Map (geolocation + live map pins)
- ML-based ambulance matching (nearest + soonest-available, not just nearest)
- Digital Prescriptions (doctor issues, patient views/downloads as PDF)
- Medical Records vault (upload/view reports, prescriptions, history timeline)
- Notifications (appointment reminders, prescription ready, order status, emergency alerts)

Tech: React + TypeScript + Tailwind, Supabase for auth/db/storage/realtime, react-router, react-query.
Design: Calm clinical-trust aesthetic — NOT generic bootstrap-blue SaaS. See design system below.


2. DESIGN SYSTEM (theme + fonts — paste as-is)

COLOR PALETTE (use CSS variables, not hardcoded hex):
--color-primary: #0F766E        /* deep teal — trust, medical, calming (NOT generic blue) */
--color-primary-light: #14B8A6
--color-primary-dark: #115E59
--color-accent: #F97316         /* warm coral-orange — CTAs, energy, used sparingly */
--color-emergency: #DC2626      /* reserved ONLY for SOS/emergency elements */
--color-success: #16A34A
--color-warning: #D97706
--color-bg: #F8FAFC             /* soft off-white, not pure white */
--color-surface: #FFFFFF
--color-surface-alt: #F1F5F9
--color-text-primary: #0F172A
--color-text-secondary: #64748B
--color-border: #E2E8F0
Dark mode: invert with --color-bg: #0B1120, --color-surface: #131C2E, keep teal/coral as accents.

TYPOGRAPHY:
- Headings: "Sora" (Google Font) — geometric, modern, slightly technical feel. Weights 600/700.
- Body: "Inter" — 400/500, excellent readability for medical text/forms.
- Numeric/vitals/data (BP, sugar levels, timers): "IBM Plex Mono" — gives a clinical/instrument feel.
- Base size 16px, 1.5 line-height for body, 1.2 for headings.

SHAPE & DEPTH:
- Border radius: 12px on cards, 8px on buttons/inputs, 999px (pill) on badges/status chips.
- Shadows: soft, diffused — shadow-sm for cards (0 1px 3px rgba(15,23,42,0.06)), shadow-md on hover.
- No harsh drop shadows. No gradients except a subtle teal→light-teal gradient on the hero/CTA sections only.

MOTION:
- Micro-interactions: button press scale(0.98), card hover lift 2px, page transitions fade+slide 150ms.
- SOS button: slow pulse animation (2s ease-in-out infinite) using --color-emergency with a soft glow ring.
- Skeleton loaders (not spinners) for lists/dashboards.

ICONOGRAPHY:
- Use lucide-react icons throughout (Stethoscope, HeartPulse, Ambulance, Pill, CalendarCheck, ShieldCheck, MapPin, Video, FileText, Bell).
- Consistent 20px/24px sizing, stroke-width 1.75.


3. IMAGE GENERATION PROMPTS (for Lovable's AI image gen / any image tool)

Use these verbatim per section — they're written to avoid generic stock-photo AI look:

Placement Prompt Landing hero "Soft flat-illustration style, diverse doctor and patient on a video call, teal and warm coral color palette, minimal medical icons floating around (heartbeat line, pill, stethoscope), clean vector art, lots of white space, no text" Empty state — no appointments "Minimal line-art illustration of a calendar with a small plant growing beside it, teal accent color, friendly and calm, flat vector, no text" Empty state — medical records "Flat vector illustration of a folder with a heartbeat line coming out of it, soft teal and orange palette, minimalist, no text" Emergency page background "Abstract soft radial gradient, deep red to dark navy, subtle pulse-ring rings pattern, calm but urgent, no text, no people" Doctor discovery banner "Flat illustration of a magnifying glass over a map pin with a small doctor icon, teal and coral, minimal, geometric, no text" Medicine store banner "Flat illustration of a delivery box with a pill bottle and small motorcycle/scooter icon, warm coral accent, clean vector style, no text" Login/signup side panel "Abstract geometric pattern of overlapping soft circles in teal, mint and cream, medical cross subtly hidden in negative space, minimal, no text"

(Avoid photorealistic "AI doctor" images — they read as fake stock photos and hurt trust; flat-vector illustration reads as a designed product.)

4. PAGE-BY-PAGE (pixel-to-pixel) SPEC

### Auth
/login, /signup — split screen: left form (email, password, "Continue with Google", role toggle
  Patient/Doctor at signup), right = illustration panel (see image prompts). Doctor signup has
  extra fields: license number, specialty dropdown, years of experience — flagged "Pending Admin Verification".

### Patient Dashboard (/dashboard)
- Top bar: logo left, search doctors center, notification bell + avatar right.
- Greeting card: "Hi {name}, here's your health snapshot" + mini vitals chips (last BP/sugar if logged).
- 4 quick-action tiles (icon + label): AI Symptom Check | Book Doctor | Order Medicine | SOS (red, pulsing, top-right pinned even on scroll on mobile).
- Upcoming Appointments carousel (doctor photo, specialty, date/time, "Join Call" button active 10 min before).
- Recent Prescriptions list (3 max) with "View all" link.
- Risk Prediction widget: small radial gauge (green/amber/red) + "Update vitals" CTA.

### AI Symptom Checker (/symptom-check)
- Chat UI, left-aligned bot bubbles (teal), right-aligned user bubbles (surface-alt).
- Structured multi-step: symptom input (chips + free text) → duration → severity slider → follow-up
  questions generated by GenAI → Result card: Urgency badge (Low/Medium/High/Emergency — color-coded),
  possible conditions (non-diagnostic disclaimer), recommended specialist, "Book with {specialist}" CTA.
- If urgency = Emergency → auto-surface SOS button + nearest ER banner.

### Doctor Discovery (/doctors)
- Left filter sidebar: specialty, location radius, availability (today/this week), rating, gender, language, price range.
- Right: doctor cards grid — photo, name, specialty, rating stars, "Next available: Today 4:30 PM", price, "Book" button.
- Doctor Profile (/doctors/:id): bio, education, reviews, calendar slot picker (react-day-picker style grid), consult type toggle (Video/In-person).

### Booking Flow (/book/:doctorId)
- Step 1: Slot picker. Step 2: Reason for visit (dropdown + notes). Step 3: Payment/confirm.
  Sticky summary card on the right (doctor, date/time, fee) throughout all 3 steps.

### Teleconsultation Room (/consult/:appointmentId)
- Full-bleed video (self view picture-in-picture bottom-right), bottom control bar (mute, camera,
  end call — red, screen share, chat toggle). Right drawer: chat + "Share Report" (pulls from Medical Records).
- Doctor side has an extra panel: patient vitals history + "Issue Prescription" button opening a form modal.

### Medicine Store (/pharmacy)
- Search bar + category chips (Pain Relief, Diabetes, Cardiac, Skincare...).
- Product grid: image, name, dosage, price, "Add to Cart".
- /cart — line items, delivery address card, ETA estimate, "Place Order".
- /orders — status stepper (Confirmed → Packed → Out for Delivery → Delivered) with live map for "Out for Delivery".

### Emergency (/emergency)
- Full-screen, background per image-gen prompt above. Giant centered SOS button (pulsing ring animation).
- On tap: 3s hold-to-confirm (prevents accidental triggers) → auto-fetches geolocation → shows nearest
  hospitals + ambulances on embedded map with ETA → "Ambulance Dispatched" status card + emergency
  contact auto-notified banner.

### Medical Records (/records)
- Timeline view (vertical line, dated entries): each entry = prescription / lab report / consultation note,
  expandable card, download icon. Filter chips by type. Upload button (top-right) for patient's own scanned reports.

### Doctor Dashboard (/doctor/dashboard)
- Today's schedule list, pending prescription requests, patient queue, quick stats (patients today,
  earnings this week, rating). "Go Online/Offline" availability toggle in top bar.

### Admin Dashboard (/admin)
- Doctor verification queue (approve/reject license), user management table, ambulance fleet status,
  platform analytics (signups, consults/day, order volume) as charts.

### Notifications (/notifications)
- Grouped by Today/Earlier, icon-coded by type (calendar/pill/truck/alert), unread = teal dot, mark-all-read.

### Profile & Settings (/profile)
- Tabs: Personal Info | Medical History (allergies, conditions, meds) | Emergency Contacts | Payment Methods | Privacy.


5. DATABASE SCHEMA (Supabase / Postgres — paste into Lovable's backend prompt)

users (id, email, password_hash, role enum['patient','doctor','admin'], full_name, phone, avatar_url,
       created_at)

patient_profiles (user_id FK, dob, gender, blood_group, allergies text[], chronic_conditions text[],
                   emergency_contact_name, emergency_contact_phone, address, lat, lng)

doctor_profiles (user_id FK, specialty, license_number, years_experience, bio, consult_fee,
                 rating_avg, is_verified bool, is_online bool, clinic_address, lat, lng)

availability_slots (id, doctor_id FK, start_time, end_time, is_booked bool)

appointments (id, patient_id FK, doctor_id FK, slot_id FK, status enum['pending','confirmed',
              'completed','cancelled'], consult_type enum['video','in_person'], reason, created_at)

symptom_checks (id, patient_id FK, input_symptoms jsonb, ai_response jsonb, urgency_level,
                suggested_specialty, created_at)

risk_predictions (id, patient_id FK, input_vitals jsonb, model_used, risk_score, risk_category,
                   created_at)

prescriptions (id, appointment_id FK, doctor_id FK, patient_id FK, medications jsonb,
               notes, pdf_url, created_at)

medical_records (id, patient_id FK, type enum['prescription','lab_report','note','upload'],
                  file_url, title, record_date, created_at)

medicines (id, name, generic_name, category, price, stock, requires_prescription bool, image_url)

orders (id, patient_id FK, items jsonb, total_amount, status enum['confirmed','packed',
        'out_for_delivery','delivered','cancelled'], delivery_address, delivery_lat, delivery_lng,
        created_at)

emergencies (id, patient_id FK, lat, lng, status enum['triggered','dispatched','arrived','resolved'],
             ambulance_id FK, hospital_id FK, created_at)

ambulances (id, driver_name, phone, vehicle_number, current_lat, current_lng, is_available bool)

hospitals (id, name, address, lat, lng, phone, has_er bool, bed_availability int)

notifications (id, user_id FK, type, title, body, is_read bool, created_at)


6. BACKEND API ENDPOINTS (REST contract)

AUTH
POST   /api/auth/signup
POST   /api/auth/login
POST   /api/auth/google
POST   /api/auth/logout
GET    /api/auth/me

PATIENT
GET    /api/patients/:id/profile
PUT    /api/patients/:id/profile
GET    /api/patients/:id/dashboard-summary

DOCTORS
GET    /api/doctors?specialty=&location=&rating=&availability=
GET    /api/doctors/:id
GET    /api/doctors/:id/slots?date=
PUT    /api/doctors/:id/availability          (toggle online/offline)
POST   /api/doctors/:id/verify                (admin only)

APPOINTMENTS
POST   /api/appointments                      { doctorId, slotId, reason, consultType }
GET    /api/appointments/upcoming?userId=&role=
PUT    /api/appointments/:id/cancel
PUT    /api/appointments/:id/complete

AI / ML
POST   /api/ai/symptom-check                  { symptoms, duration, severity }  → GenAI call
POST   /api/ai/risk-predict                   { age, bp, sugar, bmi, ... }      → ML model
POST   /api/ai/ambulance-match                { lat, lng }                     → ML ranking model

TELECONSULT
POST   /api/consult/:appointmentId/token       (video room token)
POST   /api/consult/:appointmentId/chat
POST   /api/consult/:appointmentId/prescription

PHARMACY
GET    /api/medicines?search=&category=
POST   /api/orders
GET    /api/orders/:id/status
PUT    /api/orders/:id/status                  (admin/delivery partner)

EMERGENCY
POST   /api/emergency/trigger                  { lat, lng }
GET    /api/emergency/:id/status
GET    /api/nearby/hospitals?lat=&lng=&radius=
GET    /api/nearby/ambulances?lat=&lng=&radius=

RECORDS & PRESCRIPTIONS
GET    /api/records/:patientId
POST   /api/records/upload
GET    /api/prescriptions/:patientId
GET    /api/prescriptions/:id/pdf

NOTIFICATIONS
GET    /api/notifications/:userId
PUT    /api/notifications/:id/read

ADMIN
GET    /api/admin/doctors/pending-verification
GET    /api/admin/analytics
GET    /api/admin/ambulances


7. BUILD ORDER (tell Lovable this sequence)

1. Auth + role-based routing + shell layout (sidebar/topbar per role)
2. Design system tokens (colors/fonts/spacing) as Tailwind config + globals.css
3. Patient dashboard + Doctor discovery + Booking flow (static data first)
4. Supabase schema (section 5) + wire booking/appointments to real data
5. AI Symptom Checker UI → stub endpoint → wire to real GenAI call (Anthropic/OpenAI API)
6. Teleconsultation room (use a WebRTC provider like Daily.co or Agora embed)
7. Medicine store + cart + orders
8. Emergency SOS + maps (Mapbox or Google Maps) + ambulance matching stub
9. Medical records + prescriptions (PDF generation)
10. Notifications (Supabase realtime) + Admin dashboard last

This project was built with [Lovable](https://lovable.dev).

## Build with Lovable

Continue developing this project in the [Lovable editor](https://lovable.dev/projects/13166df0-3d86-42d1-94a3-c71da72b7730).

- **Ship faster**: describe what you want to build and Lovable handles the code.
- **Stay in sync**: every change made in Lovable is committed straight to this repository.
- **Full ownership**: this code is yours. Push to `main` on GitHub and your changes sync back into Lovable, ready for your next prompt.

## Development

Prefer working locally? You need Node.js and npm — [install with nvm](https://github.com/nvm-sh/nvm#installing-and-updating).

```sh
git clone <this-repository-url>
cd <repository-name>
npm i
npm run dev
```
