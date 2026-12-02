"""
Risk prediction service using trained ML model.

This service loads the trained RandomForest model and provides inference
for health risk prediction based on patient health metrics.
"""

import logging
import joblib
import numpy as np
from pathlib import Path
from typing import Dict, Literal

from ..models.ai import RiskPredictionResult

logger = logging.getLogger(__name__)

# Model paths
MODEL_DIR = Path(__file__).parent.parent / "ml" / "models"
MODEL_PATH = MODEL_DIR / "risk_model.joblib"
SCALER_PATH = MODEL_DIR / "risk_scaler.joblib"
COLUMNS_PATH = MODEL_DIR / "feature_columns.joblib"

# Global model cache
_model = None
_scaler = None
_feature_columns = None


def load_model():
    """Load trained model from disk."""
    global _model, _scaler, _feature_columns
    
    if _model is not None:
        return _model, _scaler, _feature_columns
    
    try:
        logger.info(f"Loading model from {MODEL_PATH}")
        
        if not MODEL_PATH.exists():
            logger.error(f"Model file not found: {MODEL_PATH}")
            logger.info("Run 'python app/ml/train_risk_model.py' to train the model")
            raise FileNotFoundError(f"Model not found at {MODEL_PATH}")
        
        _model = joblib.load(MODEL_PATH)
        _scaler = joblib.load(SCALER_PATH)
        _feature_columns = joblib.load(COLUMNS_PATH)
        
        logger.info("Model loaded successfully")
        return _model, _scaler, _feature_columns
        
    except Exception as e:
        logger.error(f"Failed to load model: {e}")
        raise


def predict_health_risk(features: Dict[str, float]) -> RiskPredictionResult:
    """
    Predict health risk based on patient health metrics.
    
    Args:
        features: Dict with keys: age, systolic_bp, diastolic_bp, blood_sugar, bmi, smoker, family_history
        
    Returns:
        RiskPredictionResult with risk score, category, factors, and recommendations
    """
    try:
        # Load model
        model, scaler, feature_columns = load_model()
        
        # Prepare input features in correct order
        feature_values = np.array([[
            features.get('age', 0),
            features.get('systolic_bp', 0),
            features.get('diastolic_bp', 0),
            features.get('blood_sugar', 0),
            features.get('bmi', 0),
            features.get('smoker', 0),
            features.get('family_history', 0)
        ]])
        
        # Scale features
        feature_values_scaled = scaler.transform(feature_values)
        
        # Get prediction and probability
        prediction = model.predict(feature_values_scaled)[0]
        probabilities = model.predict_proba(feature_values_scaled)[0]
        
        # Risk score (0-100)
        risk_score = probabilities[1] * 100
        
        # Risk category
        if risk_score < 30:
            risk_category = "low"
        elif risk_score < 60:
            risk_category = "moderate"
        else:
            risk_category = "high"
        
        # Get feature importance from model
        feature_importance = dict(zip(feature_columns, model.feature_importances_))
        
        # Identify top contributing factors
        patient_values = {
            'age': features.get('age', 0),
            'systolic_bp': features.get('systolic_bp', 0),
            'diastolic_bp': features.get('diastolic_bp', 0),
            'blood_sugar': features.get('blood_sugar', 0),
            'bmi': features.get('bmi', 0),
            'smoker': features.get('smoker', 0),
            'family_history': features.get('family_history', 0)
        }
        
        # Calculate risk contribution for each factor
        risk_contributions = []
        
        # Analyze each risk factor
        if patient_values['blood_sugar'] > 150:
            risk_contributions.append((
                "High blood sugar",
                patient_values['blood_sugar'],
                feature_importance.get('blood_sugar', 0)
            ))
        
        if patient_values['systolic_bp'] > 140 or patient_values['diastolic_bp'] > 90:
            risk_contributions.append((
                "High blood pressure",
                max(patient_values['systolic_bp'], patient_values['diastolic_bp']),
                feature_importance.get('systolic_bp', 0) + feature_importance.get('diastolic_bp', 0)
            ))
        
        if patient_values['bmi'] > 30:
            risk_contributions.append((
                "Elevated BMI (overweight)",
                patient_values['bmi'],
                feature_importance.get('bmi', 0)
            ))
        
        if patient_values['age'] > 60:
            risk_contributions.append((
                "Age > 60 years",
                patient_values['age'],
                feature_importance.get('age', 0)
            ))
        
        if patient_values['smoker'] == 1:
            risk_contributions.append((
                "Smoking status",
                1,
                feature_importance.get('smoker', 0)
            ))
        
        if patient_values['family_history'] == 1:
            risk_contributions.append((
                "Family history of disease",
                1,
                feature_importance.get('family_history', 0)
            ))
        
        # Sort by importance and get top 3
        risk_contributions.sort(key=lambda x: x[2], reverse=True)
        top_factors = [factor[0] for factor in risk_contributions[:3]]
        
        if not top_factors:
            top_factors = ["All metrics within normal range"]
        
        # Generate recommendations based on risk category
        recommendations = generate_recommendations(risk_category, patient_values, top_factors)
        
        logger.info(f"Risk prediction: {risk_category} (score: {risk_score:.1f})")
        
        return RiskPredictionResult(
            risk_score=round(risk_score, 1),
            risk_category=risk_category,
            top_factors=top_factors,
            recommendations=recommendations
        )
        
    except FileNotFoundError:
        logger.error("Model not trained. Run app/ml/train_risk_model.py first")
        # Return default result for missing model
        return RiskPredictionResult(
            risk_score=50.0,
            risk_category="moderate",
            top_factors=["Model not available"],
            recommendations=["Please consult with a healthcare provider"]
        )
    except Exception as e:
        logger.error(f"Prediction failed: {e}")
        raise


def generate_recommendations(
    risk_category: Literal["low", "moderate", "high"],
    patient_values: Dict[str, float],
    top_factors: list
) -> list:
    """
    Generate health recommendations based on risk category and factors.
    """
    recommendations = []
    
    # Based on risk category
    if risk_category == "low":
        recommendations.append("Maintain your current healthy lifestyle")
        recommendations.append("Continue regular health check-ups (annually)")
        recommendations.append("Stay physically active with at least 150 minutes of exercise per week")
    
    elif risk_category == "moderate":
        recommendations.append("Schedule a comprehensive health assessment with your doctor")
        recommendations.append("Increase physical activity to 30 minutes daily")
        recommendations.append("Monitor your health metrics regularly")
    
    else:  # high risk
        recommendations.append("⚠️ Schedule an urgent appointment with your healthcare provider")
        recommendations.append("Seek specialist evaluation based on your risk factors")
        recommendations.append("Begin lifestyle modifications immediately")
    
    # Specific recommendations based on factors
    if patient_values['blood_sugar'] > 150:
        recommendations.append("Reduce sugar and refined carbohydrate intake")
        recommendations.append("Increase fiber-rich foods in your diet")
        recommendations.append("Consider glucose monitoring as recommended by your doctor")
    
    if patient_values['systolic_bp'] > 140 or patient_values['diastolic_bp'] > 90:
        recommendations.append("Reduce sodium intake to less than 2,300 mg per day")
        recommendations.append("Manage stress through meditation or yoga")
        recommendations.append("Limit alcohol consumption")
    
    if patient_values['bmi'] > 30:
        recommendations.append("Aim for gradual weight loss of 1-2 pounds per week")
        recommendations.append("Work with a nutritionist for a personalized diet plan")
        recommendations.append("Incorporate both cardio and strength training")
    
    if patient_values['smoker'] == 1:
        recommendations.append("⚠️ Smoking is a major risk factor. Seek smoking cessation support")
        recommendations.append("Consider nicotine replacement therapy or counseling")
    
    if patient_values['age'] > 60:
        recommendations.append("Have more frequent health check-ups (every 6 months)")
        recommendations.append("Stay up-to-date with recommended vaccinations")
    
    # Remove duplicates while preserving order
    seen = set()
    unique_recommendations = []
    for rec in recommendations:
        if rec not in seen:
            seen.add(rec)
            unique_recommendations.append(rec)
    
    # Return top 5 recommendations
    return unique_recommendations[:5]


def get_model_info() -> Dict:
    """
    Get information about the loaded model.
    """
    try:
        model, scaler, feature_columns = load_model()
        
        return {
            "model_type": "RandomForest",
            "n_estimators": model.n_estimators,
            "max_depth": model.max_depth,
            "feature_count": len(feature_columns),
            "features": feature_columns,
            "status": "ready"
        }
    except Exception as e:
        logger.error(f"Failed to get model info: {e}")
        return {
            "status": "error",
            "message": str(e)
        }
