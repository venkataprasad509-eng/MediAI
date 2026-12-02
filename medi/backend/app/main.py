from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
import logging
import time
from pathlib import Path

from .config import settings
from .routers import (
    auth,
    patients,
    doctors,
    appointments,
    ai,
    consult,
    pharmacy,
    emergency,
    records,
    notifications,
    admin,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO if settings.environment == "production" else logging.DEBUG,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="MediConnect API",
    description="Telehealth platform backend API with AI-powered symptom checking, appointment booking, pharmacy management, and emergency services",
    version="1.0.0",
    docs_url="/docs" if settings.environment != "production" else None,
    redoc_url="/redoc" if settings.environment != "production" else None,
    openapi_url="/openapi.json" if settings.environment != "production" else None
)

# Serve static files (HTML, CSS, JS)
static_dir = Path(__file__).parent.parent / "public"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

# Security middleware - only allow trusted hosts in production
if settings.environment == "production":
    app.add_middleware(
        TrustedHostMiddleware, 
        allowed_hosts=["api.mediconnect.com", "*.mediconnect.com"]
    )

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["*"]
)

# Request timing and authentication middleware
@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start_time = time.time()
    
    # Log incoming request
    logger.debug(f"Incoming: {request.method} {request.url.path}")
    
    response = await call_next(request)
    process_time = time.time() - start_time
    
    response.headers["X-Process-Time"] = str(process_time)
    response.headers["X-API-Version"] = "1.0.0"
    
    # Log response
    logger.info(f"{request.method} {request.url.path} - {response.status_code} - {process_time:.3f}s")
    
    return response

# Security headers middleware
@app.middleware("http") 
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    
    if settings.environment == "production":
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    
    return response

# Global exception handlers
@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    logger.error(f"HTTP error: {exc.status_code} - {exc.detail}")
    # exc.detail may be a dict (from our routers) or a plain string
    if isinstance(exc.detail, dict):
        message = exc.detail.get("message", str(exc.detail))
        code = exc.detail.get("code", f"HTTP_{exc.status_code}")
    else:
        message = str(exc.detail) if exc.detail else f"HTTP {exc.status_code}"
        code = f"HTTP_{exc.status_code}"
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": True,
            "message": message,
            "code": code,
            "path": str(request.url.path)
        }
    )

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    logger.error(f"Validation error: {exc.errors()}")
    return JSONResponse(
        status_code=422,
        content={
            "error": True,
            "message": "Validation error",
            "code": "VALIDATION_ERROR",
            "details": exc.errors()
        }
    )

@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unexpected error: {type(exc).__name__}: {str(exc)}")
    return JSONResponse(
        status_code=500,
        content={
            "error": True,
            "message": "Internal server error" if settings.environment == "production" else str(exc),
            "code": "INTERNAL_ERROR"
        }
    )

# Startup and shutdown events
@app.on_event("startup")
async def startup_event():
    logger.info("Starting MediConnect API...")
    logger.info(f"Environment: {settings.environment}")
    logger.info(f"CORS Origins: {settings.cors_origins}")
    
    # Initialize Supabase service (lazy-loaded, won't block startup)
    from .services.supabase_client import get_supabase_service
    service = get_supabase_service()
    logger.info("Supabase service initialized (lazy-loaded)")
    
@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Shutting down MediConnect API...")
    
    # Close Supabase connections
    from .services.supabase_client import get_supabase_service
    service = get_supabase_service()
    await service.close()

# Health check endpoint
@app.get("/health")
async def health_check():
    return JSONResponse(
        status_code=200,
        content={
            "status": "healthy",
            "environment": settings.environment,
            "version": "1.0.0",
            "timestamp": time.time()
        }
    )

# Root endpoint
@app.get("/")
async def root():
    """Serve the registration/login page"""
    html_file = Path(__file__).parent.parent / "public" / "index.html"
    if html_file.exists():
        return FileResponse(html_file, media_type="text/html")
    
    return JSONResponse(
        status_code=200,
        content={
            "message": "Welcome to MediConnect API",
            "version": "1.0.0",
            "documentation": "/docs" if settings.environment != "production" else "Contact admin for API documentation"
        }
    )

# Include routers
app.include_router(auth.router, prefix="/api/auth", tags=["Authentication"])
app.include_router(patients.router, prefix="/api/patients", tags=["Patients"])
app.include_router(doctors.router, prefix="/api/doctors", tags=["Doctors"])
app.include_router(appointments.router, prefix="/api/appointments", tags=["Appointments"])
app.include_router(ai.router, prefix="/api/ai", tags=["AI & ML"])
app.include_router(consult.router, prefix="/api/consult", tags=["Teleconsult"])
app.include_router(pharmacy.router, prefix="/api", tags=["Pharmacy"])
app.include_router(emergency.router, prefix="/api", tags=["Emergency"])
app.include_router(records.router, prefix="/api", tags=["Medical Records"])
app.include_router(notifications.router, prefix="/api/notifications", tags=["Notifications"])
app.include_router(admin.router, prefix="/api/admin", tags=["Admin"])

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)