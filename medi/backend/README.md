# MediConnect Backend

A comprehensive telehealth platform backend API built with FastAPI, featuring AI-powered symptom checking, appointment management, pharmacy services, and emergency dispatch.

## Features

- 🔐 **JWT Authentication & Role-based Access Control**
- 🤖 **AI-Powered Symptom Checking** (Groq LLM integration)
- 📊 **ML Risk Prediction Models** (scikit-learn)
- 🏥 **Doctor Directory & Appointment Booking**
- 💊 **Pharmacy Management with Inventory Control**
- 🚑 **Emergency Services with Ambulance Dispatch**
- 📋 **Medical Records & Prescription Management**
- 📱 **Real-time Notifications**
- 👨‍💼 **Admin Dashboard & Analytics**

## Tech Stack

- **Backend**: FastAPI (Python 3.11+)
- **Database**: Supabase (PostgreSQL)
- **AI/ML**: Groq API, scikit-learn
- **Authentication**: Supabase Auth + JWT
- **File Storage**: Supabase Storage
- **Task Queue**: APScheduler
- **PDF Generation**: ReportLab

## Quick Start

### ⚡ Fastest Way (Windows)

**Double-click `start_server.bat` or run:**
```bash
start_server.bat
```

This will install dependencies and start the server automatically!

**See detailed instructions in [QUICKSTART.md](QUICKSTART.md)**

### Option 1: Automated Setup (Recommended)

```bash
# Clone and navigate to backend
cd backend

# Run the development setup script
python run_dev.py
```

### Option 2: Manual Setup

1. **Create virtual environment:**
```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Linux/Mac
source venv/bin/activate
```

2. **Install dependencies:**
```bash
pip install -r requirements.txt
```

3. **Environment setup:**
```bash
cp .env.example .env
# Edit .env with your actual values
```

4. **Train ML models:**
```bash
# Train the health risk prediction model
python app/ml/train_risk_model.py

# This generates the model file: app/ml/models/risk_model.joblib
```

5. **Run the server:**
```bash
uvicorn app.main:app --reload --port 8000
```

### Option 3: Docker Setup

```bash
# Build and run with Docker Compose
docker-compose up --build

# Or build and run manually
docker build -t mediconnect-backend .
docker run -p 8000:8000 --env-file .env mediconnect-backend
```

## Environment Variables

Copy `.env.example` to `.env` and fill in these required values:

```env
# Supabase Configuration
SUPABASE_URL=your_supabase_project_url
SUPABASE_SERVICE_ROLE_KEY=your_service_role_key
SUPABASE_JWT_SECRET=your_jwt_secret

# AI/ML APIs
GROQ_API_KEY=your_groq_api_key
MAPBOX_API_KEY=your_mapbox_api_key  # Optional, for location services

# Application Settings
ENVIRONMENT=development
CORS_ORIGINS=http://localhost:5173,http://localhost:3000
```

## API Documentation

Once running, access the interactive API documentation:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
- **Health Check**: http://localhost:8000/health

## API Endpoints Overview

### Authentication
- `GET /api/auth/me` - Get current user profile

### Patients
- `GET /api/patients/{id}/profile` - Get patient profile
- `PUT /api/patients/{id}/profile` - Update patient profile  
- `GET /api/patients/{id}/dashboard-summary` - Patient dashboard data

### Doctors
- `GET /api/doctors` - Search doctors with filters
- `GET /api/doctors/{id}` - Get doctor details
- `GET /api/doctors/{id}/slots` - Get available appointment slots

### AI & ML
- `POST /api/ai/symptom-check` - AI symptom analysis
- `POST /api/ai/risk-predict` - Health risk prediction
- `POST /api/ai/ambulance-match` - Emergency ambulance matching

### Appointments
- `POST /api/appointments` - Book appointment
- `GET /api/appointments/upcoming` - List upcoming appointments
- `PUT /api/appointments/{id}/cancel` - Cancel appointment

### Pharmacy
- `GET /api/medicines` - Search medicines
- `POST /api/orders` - Place medicine order
- `GET /api/orders/{id}/status` - Check order status

### Emergency
- `POST /api/emergency/trigger` - Trigger emergency response
- `GET /api/nearby/hospitals` - Find nearby hospitals
- `GET /api/nearby/ambulances` - Find nearby ambulances

## Database Setup

The backend uses Supabase (PostgreSQL). Database migrations are stored in `app/db/migrations/` and should be run manually against your Supabase instance.

### Migration Setup

1. Set up your Supabase project at https://supabase.com
2. Get your project URL and service role key from the Supabase dashboard
3. Run the database migrations:

```bash
# Set environment variables
export SUPABASE_URL="https://your-project.supabase.co"
export SUPABASE_SERVICE_ROLE_KEY="your_service_role_key"

# Run migrations
python run_migrations.py

# Check migration status
python run_migrations.py --list
```

### Manual Migration (Alternative)

You can also run migrations manually in the Supabase SQL editor:

1. Open your Supabase dashboard → SQL Editor
2. Copy and execute each migration file in order (001, 002, 003...)
3. The migrations create all necessary tables, indexes, RLS policies, and functions

### Key Database Features

- **Row Level Security**: All tables have RLS policies for data isolation
- **Atomic Inventory**: Race-condition-free pharmacy stock management
- **Geospatial Queries**: Emergency services with location-based ambulance dispatch
- **AI-Ready Schema**: Supports LangChain-generated summaries and recommendations
- **Audit Trails**: Complete tracking of inventory changes and user actions

## Development

### Code Structure

```
app/
├── main.py              # FastAPI application setup
├── config.py            # Configuration settings  
├── deps.py              # Dependencies & auth
├── models/              # Pydantic schemas
├── routers/             # API route handlers
├── services/            # Business logic services
├── ml/                  # Machine learning models
└── db/                  # Database migrations
```

### Running Tests

```bash
# Install test dependencies
pip install pytest pytest-asyncio httpx

# Run tests
pytest tests/
```

### Code Quality

```bash
# Format code
black app/

# Type checking  
mypy app/

# Linting
flake8 app/
```

## Production Deployment

1. Set `ENVIRONMENT=production` in your `.env`
2. Use a production WSGI server like Gunicorn
3. Set up proper logging and monitoring
4. Configure rate limiting and security headers
5. Use managed database and Redis instances

```bash
# Production server example
gunicorn app.main:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000
```

## Security Features

- JWT token validation with Supabase
- Role-based access control (Patient, Doctor, Admin)
- Request rate limiting
- Input validation with Pydantic
- SQL injection protection
- CORS configuration
- Trusted host validation in production

## Monitoring

- Health check endpoint: `/health`
- Request timing headers
- Structured logging
- Error tracking and reporting

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests for new functionality
5. Submit a pull request

## License

This project is proprietary software for MediConnect telehealth platform.