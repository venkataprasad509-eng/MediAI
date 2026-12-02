# ML Models for MediConnect

This directory contains machine learning models for health risk prediction.

## Models

### Risk Prediction Model

**Purpose**: Predict patient health risk based on vital signs and health metrics.

**Type**: RandomForest Classifier (scikit-learn)

**Training Data**:
- 1000 synthetic samples based on health risk factors
- Features: age, systolic_bp, diastolic_bp, blood_sugar, BMI, smoker, family_history
- Target: high_risk (binary classification)

**Performance** (on test set):
- Accuracy: ~85-90%
- Precision: ~80-85%
- Recall: ~80-85%
- F1 Score: ~80-85%
- ROC AUC: ~0.90

## Training the Model

```bash
cd backend
python app/ml/train_risk_model.py
```

This will:
1. Generate 1000 synthetic training samples
2. Train a RandomForest classifier
3. Evaluate on test set
4. Save model to `app/ml/models/risk_model.joblib`
5. Save scaler to `app/ml/models/risk_scaler.joblib`
6. Save feature columns to `app/ml/models/feature_columns.joblib`

## Using the Model

### In Python Code

```python
from app.services.risk_model import predict_health_risk

features = {
    "age": 45,
    "systolic_bp": 130,
    "diastolic_bp": 85,
    "blood_sugar": 120,
    "bmi": 28,
    "smoker": 0,
    "family_history": 1
}

result = predict_health_risk(features)
# Returns: RiskPredictionResult with risk_score, risk_category, top_factors, recommendations
```

### Via API Endpoint

```bash
POST /api/ai/risk-predict

{
    "age": 45,
    "systolic_bp": 130,
    "diastolic_bp": 85,
    "blood_sugar": 120,
    "bmi": 28,
    "smoker": false,
    "family_history": true
}
```

Response:
```json
{
    "risk_score": 65.3,
    "risk_category": "high",
    "top_factors": [
        "High blood pressure",
        "Family history of disease",
        "Elevated BMI (overweight)"
    ],
    "recommendations": [
        "⚠️ Schedule an urgent appointment with your healthcare provider",
        "Seek specialist evaluation based on your risk factors",
        "Reduce sodium intake to less than 2,300 mg per day",
        "Manage stress through meditation or yoga",
        "Aim for gradual weight loss of 1-2 pounds per week"
    ]
}
```

## Feature Importance

The model uses these features in order of typical importance:

1. **Blood Sugar** - Glucose level indicator
2. **Systolic BP** - Upper blood pressure reading
3. **Diastolic BP** - Lower blood pressure reading
4. **BMI** - Body Mass Index
5. **Age** - Patient age
6. **Smoker** - Smoking status
7. **Family History** - Family medical history

## Risk Categories

- **Low Risk**: Score 0-30 → Maintain current lifestyle
- **Moderate Risk**: Score 30-60 → Seek assessment and lifestyle changes
- **High Risk**: Score 60-100 → Urgent medical consultation required

## Production Considerations

### Real Data Training

For production, replace the synthetic data generation with real patient data:

```python
def load_production_data():
    # Load from database
    from app.services.supabase_client import get_supabase
    
    supabase = get_supabase()
    response = supabase.table("patient_health_metrics").select("*").execute()
    
    df = pd.DataFrame(response.data)
    # Feature engineering...
    return df
```

### Model Retraining

Implement periodic model retraining:

```python
# In app/main.py or scheduler
from apscheduler.schedulers.background import BackgroundScheduler

scheduler = BackgroundScheduler()
scheduler.add_job(retrain_model, 'cron', day_of_week='sun', hour=2)
scheduler.start()

def retrain_model():
    df = load_production_data()
    model, scaler, columns = train_model(df)
    save_model(model, scaler, columns)
```

### Model Versioning

Keep versioned models:

```
models/
  risk_model_v1.joblib
  risk_model_v2.joblib
  risk_model_v3.joblib  ← current
  risk_scaler_v3.joblib
```

### Model Monitoring

Track model performance over time:

```python
def log_prediction(prediction, actual_outcome):
    """Log predictions for monitoring model drift."""
    supabase.table("model_predictions").insert({
        "prediction": prediction,
        "actual": actual_outcome,
        "created_at": datetime.now()
    }).execute()
```

## Security & Privacy

- **Patient Data**: Never store raw patient data with model files
- **Predictions**: Log prediction results for audit trails
- **Access Control**: Only authenticated users can call prediction endpoint
- **Data Validation**: Input validation before prediction

## Troubleshooting

### Model Not Found

```
FileNotFoundError: Model not found at app/ml/models/risk_model.joblib
```

Solution: Run `python app/ml/train_risk_model.py`

### Poor Prediction Quality

1. Collect more real patient data
2. Add new features (exercise, diet, alcohol consumption)
3. Use more advanced models (XGBoost, LightGBM)
4. Implement hyperparameter tuning
5. Add medical domain expertise to feature engineering

### Prediction Latency

For high-volume predictions:
1. Use model caching (already implemented)
2. Implement batch prediction
3. Use GPU acceleration if available
4. Consider model quantization

## References

- Scikit-learn: https://scikit-learn.org/stable/
- RandomForest: https://scikit-learn.org/stable/modules/ensemble.html#forests
- Model Evaluation: https://scikit-learn.org/stable/modules/model_evaluation.html
- Feature Scaling: https://scikit-learn.org/stable/modules/preprocessing.html
