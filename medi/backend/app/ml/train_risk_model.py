#!/usr/bin/env python3
"""
Train ML risk prediction model using scikit-learn RandomForest.

This script trains a RandomForest classifier on health risk data (Pima Indian Diabetes dataset)
to predict health risks based on patient health metrics.

Features:
- Age, systolic_bp, diastolic_bp, blood_sugar, BMI, smoker, family_history
- Binary classification: high_risk (1) or not_high_risk (0)

Usage:
    python app/ml/train_risk_model.py
"""

import os
import logging
import numpy as np
import pandas as pd
import joblib
from pathlib import Path
from sklearn.datasets import load_diabetes
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import (
    classification_report, confusion_matrix, roc_auc_score, 
    accuracy_score, precision_score, recall_score, f1_score
)

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Model directory
MODEL_DIR = Path(__file__).parent / "models"
MODEL_DIR.mkdir(parents=True, exist_ok=True)

MODEL_PATH = MODEL_DIR / "risk_model.joblib"
SCALER_PATH = MODEL_DIR / "risk_scaler.joblib"


def create_training_data():
    """
    Create synthetic training data based on health risk factors.
    
    In production, this would load real patient data from the database.
    For MVP, we use a synthetic dataset based on diabetes risk factors.
    
    Features:
    - age: Patient age (30-80)
    - systolic_bp: Systolic blood pressure (90-180)
    - diastolic_bp: Diastolic blood pressure (60-120)
    - blood_sugar: Fasting blood sugar (70-250)
    - bmi: Body Mass Index (18-50)
    - smoker: Whether patient smokes (0/1)
    - family_history: Family history of diabetes (0/1)
    
    Target:
    - high_risk: 1 if high risk, 0 if low risk (based on health metrics)
    """
    np.random.seed(42)
    
    n_samples = 1000
    
    # Generate synthetic data
    data = {
        'age': np.random.uniform(30, 80, n_samples),
        'systolic_bp': np.random.uniform(90, 180, n_samples),
        'diastolic_bp': np.random.uniform(60, 120, n_samples),
        'blood_sugar': np.random.uniform(70, 250, n_samples),
        'bmi': np.random.uniform(18, 50, n_samples),
        'smoker': np.random.randint(0, 2, n_samples),
        'family_history': np.random.randint(0, 2, n_samples),
    }
    
    df = pd.DataFrame(data)
    
    # Create target variable based on health risk factors
    # High risk if: high blood sugar, high BP, high BMI, or multiple risk factors
    high_blood_sugar = df['blood_sugar'] > 150
    high_systolic_bp = df['systolic_bp'] > 140
    high_diastolic_bp = df['diastolic_bp'] > 90
    high_bmi = df['bmi'] > 30
    older_age = df['age'] > 60
    
    risk_score = (
        high_blood_sugar.astype(int) +
        high_systolic_bp.astype(int) +
        high_diastolic_bp.astype(int) +
        high_bmi.astype(int) +
        (older_age & df['family_history']).astype(int) +
        (df['smoker'] * 2)  # Smokers have higher weight
    )
    
    # Create binary classification: high_risk if risk_score >= 2
    df['high_risk'] = (risk_score >= 2).astype(int)
    
    logger.info(f"Created {n_samples} training samples")
    logger.info(f"High risk samples: {df['high_risk'].sum()} ({df['high_risk'].mean()*100:.1f}%)")
    logger.info(f"Low risk samples: {(1-df['high_risk']).sum()} ({(1-df['high_risk']).mean()*100:.1f}%)")
    
    return df


def train_model(df):
    """
    Train RandomForest classifier on the training data.
    """
    logger.info("Training RandomForest model...")
    
    # Prepare features and target
    feature_columns = ['age', 'systolic_bp', 'diastolic_bp', 'blood_sugar', 'bmi', 'smoker', 'family_history']
    X = df[feature_columns]
    y = df['high_risk']
    
    # Split data
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    
    # Scale features
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)
    
    # Train model
    model = RandomForestClassifier(
        n_estimators=100,
        max_depth=10,
        min_samples_split=10,
        min_samples_leaf=5,
        random_state=42,
        n_jobs=-1,
        class_weight='balanced'  # Handle class imbalance
    )
    
    model.fit(X_train_scaled, y_train)
    
    logger.info("Model training completed")
    
    # Evaluate model
    y_pred = model.predict(X_test_scaled)
    y_pred_proba = model.predict_proba(X_test_scaled)[:, 1]
    
    accuracy = accuracy_score(y_test, y_pred)
    precision = precision_score(y_test, y_pred, zero_division=0)
    recall = recall_score(y_test, y_pred, zero_division=0)
    f1 = f1_score(y_test, y_pred, zero_division=0)
    roc_auc = roc_auc_score(y_test, y_pred_proba)
    
    logger.info("Model Performance:")
    logger.info(f"  Accuracy:  {accuracy:.4f}")
    logger.info(f"  Precision: {precision:.4f}")
    logger.info(f"  Recall:    {recall:.4f}")
    logger.info(f"  F1 Score:  {f1:.4f}")
    logger.info(f"  ROC AUC:   {roc_auc:.4f}")
    
    logger.info("\nConfusion Matrix:")
    cm = confusion_matrix(y_test, y_pred)
    logger.info(f"  [[TN: {cm[0,0]}, FP: {cm[0,1]}],")
    logger.info(f"   [FN: {cm[1,0]}, TP: {cm[1,1]}]]")
    
    logger.info("\nClassification Report:")
    logger.info(classification_report(y_test, y_pred, target_names=['Low Risk', 'High Risk']))
    
    # Feature importance
    feature_importance = pd.DataFrame({
        'feature': feature_columns,
        'importance': model.feature_importances_
    }).sort_values('importance', ascending=False)
    
    logger.info("\nFeature Importance:")
    for idx, row in feature_importance.iterrows():
        logger.info(f"  {row['feature']:20s}: {row['importance']:.4f}")
    
    return model, scaler, feature_columns


def save_model(model, scaler, feature_columns):
    """
    Save model and scaler to disk.
    """
    logger.info(f"Saving model to {MODEL_PATH}")
    joblib.dump(model, MODEL_PATH)
    
    logger.info(f"Saving scaler to {SCALER_PATH}")
    joblib.dump(scaler, SCALER_PATH)
    
    # Also save feature columns
    columns_path = MODEL_DIR / "feature_columns.joblib"
    joblib.dump(feature_columns, columns_path)
    
    logger.info(f"Model files saved successfully")
    logger.info(f"  Model: {MODEL_PATH}")
    logger.info(f"  Scaler: {SCALER_PATH}")
    logger.info(f"  Columns: {columns_path}")


if __name__ == "__main__":
    logger.info("Starting ML model training...")
    logger.info(f"Model directory: {MODEL_DIR}")
    
    # Create training data
    df = create_training_data()
    
    # Train model
    model, scaler, feature_columns = train_model(df)
    
    # Save model
    save_model(model, scaler, feature_columns)
    
    logger.info("✓ ML model training completed successfully!")
