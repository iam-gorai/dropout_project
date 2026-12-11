from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import List
import numpy as np
import pandas as pd
import joblib
import os
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Dropout Risk Predictor API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:5174",
                   "http://localhost:3000", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---- Defaults used when a field is missing (rural Jharkhand averages) ----
DEFAULTS = {
    "class": 5,
    "gender": 1,                  # 1 = M, 0 = F
    "age": 11,
    "avg_exam_score": 52.0,
    "ever_failed": 0,
    "times_failed": 0,
    "financial_stress": 2,        # 1 = low, 2 = medium, 3 = high
    "distance_km": 3.0,
    "num_siblings": 2,
    "has_siblings": 1,
    "parents_alive_status": 2,    # 0 = none, 1 = one, 2 = both
    "mother_edu_years": 4,
}

# Order MUST match train_model.py FEATURE_COLS exactly
FEATURE_COLS = [
    "class", "gender", "age", "attendance_pct", "avg_exam_score",
    "ever_failed", "times_failed", "financial_stress", "distance_km",
    "num_siblings", "has_siblings", "parents_alive_status", "mother_edu_years",
]

# Friendly labels for the dashboard chart
FEATURE_LABELS = {
    "class": "Class",
    "gender": "Gender",
    "age": "Age",
    "attendance_pct": "Attendance %",
    "avg_exam_score": "Exam score",
    "ever_failed": "Ever failed",
    "times_failed": "Times failed",
    "financial_stress": "Financial stress",
    "distance_km": "Distance (km)",
    "num_siblings": "Siblings",
    "has_siblings": "Has siblings",
    "parents_alive_status": "Parents alive",
    "mother_edu_years": "Mother education",
}

MODEL_PATH = os.path.join(os.path.dirname(__file__), "..", "model", "dropout_model.pkl")
model = None


def get_model():
    global model
    if model is None:
        if os.path.exists(MODEL_PATH):
            model = joblib.load(MODEL_PATH)
            logger.info("Model loaded.")
        else:
            logger.warning("Model not found. Run train_model.py first.")
    return model


class StudentInput(BaseModel):
    name: str = "Unknown"
    roll_no: str = ""
    # required
    attendance_pct: float = Field(..., ge=0, le=100)
    # optional (fall back to DEFAULTS)
    student_class: int = Field(DEFAULTS["class"], alias="class", ge=1, le=12)
    gender: int = DEFAULTS["gender"]
    age: int = Field(DEFAULTS["age"], ge=4, le=20)
    avg_exam_score: float = Field(DEFAULTS["avg_exam_score"], ge=0, le=100)
    ever_failed: int = DEFAULTS["ever_failed"]
    times_failed: int = Field(DEFAULTS["times_failed"], ge=0, le=10)
    financial_stress: int = Field(DEFAULTS["financial_stress"], ge=1, le=3)
    distance_km: float = Field(DEFAULTS["distance_km"], ge=0)
    num_siblings: int = Field(DEFAULTS["num_siblings"], ge=0, le=15)
    has_siblings: int = DEFAULTS["has_siblings"]
    parents_alive_status: int = Field(DEFAULTS["parents_alive_status"], ge=0, le=2)
    mother_edu_years: int = Field(DEFAULTS["mother_edu_years"], ge=0, le=20)

    class Config:
        populate_by_name = True   # accept both "class" and "student_class"


class PredictionResult(BaseModel):
    name: str
    roll_no: str
    attendance_pct: float
    dropout_prob: float
    risk_level: str
    risk_color: str
    actions: List[str]


class BatchInput(BaseModel):
    students: List[StudentInput]


def compute_risk(prob):
    if prob >= 0.65:
        return "HIGH", "red"
    elif prob >= 0.35:
        return "MEDIUM", "yellow"
    else:
        return "LOW", "green"


def recommend_actions(s, prob):
    actions = []
    if s.attendance_pct < 60:
        actions.append("Attendance below 60% — schedule a home visit immediately.")
    if s.avg_exam_score < 35:
        actions.append("Very low exam scores — enrol in remedial coaching classes.")
    if s.distance_km > 5:
        actions.append("Distance > 5 km — check availability of transport support.")
    if s.financial_stress >= 3:
        actions.append("High financial stress — inform about scholarship and mid-day meal schemes.")
    if s.times_failed >= 2:
        actions.append("Multiple past failures — provide one-on-one academic support.")
    if s.parents_alive_status < 2:
        actions.append("One or both parents not present — connect with the welfare officer.")
    if s.mother_edu_years <= 2:
        actions.append("Low parental education — involve family in counselling sessions.")
    if not actions:
        actions.append("No critical risk flags. Continue regular monitoring.")
    return actions


def predict_student(s):
    mdl = get_model()
    if mdl is None:
        raise HTTPException(status_code=503, detail="Model not loaded. Run train_model.py first.")
    row = pd.DataFrame([{
        "class": s.student_class,
        "gender": s.gender,
        "age": s.age,
        "attendance_pct": s.attendance_pct,
        "avg_exam_score": s.avg_exam_score,
        "ever_failed": s.ever_failed,
        "times_failed": s.times_failed,
        "financial_stress": s.financial_stress,
        "distance_km": s.distance_km,
        "num_siblings": s.num_siblings,
        "has_siblings": s.has_siblings,
        "parents_alive_status": s.parents_alive_status,
        "mother_edu_years": s.mother_edu_years,
    }])[FEATURE_COLS]
    prob = float(mdl.predict_proba(row)[0][1])
    risk_level, risk_color = compute_risk(prob)
    return PredictionResult(
        name=s.name,
        roll_no=s.roll_no,
        attendance_pct=s.attendance_pct,
        dropout_prob=round(prob * 100, 1),
        risk_level=risk_level,
        risk_color=risk_color,
        actions=recommend_actions(s, prob),
    )


@app.get("/api/health")
def health():
    mdl = get_model()
    return {"status": "ok", "model_loaded": mdl is not None}


@app.post("/api/predict", response_model=PredictionResult)
def predict_single(student: StudentInput):
    return predict_student(student)


@app.post("/api/predict/batch", response_model=List[PredictionResult])
def predict_batch(payload: BatchInput):
    results = [predict_student(s) for s in payload.students]
    order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
    results.sort(key=lambda r: (order[r.risk_level], -r.dropout_prob))
    return results


@app.get("/api/feature-importance")
def feature_importance():
    mdl = get_model()
    if mdl is None or not hasattr(mdl, "feature_importances_"):
        raise HTTPException(status_code=503, detail="Model not available.")
    fi = {FEATURE_LABELS.get(col, col): imp
          for col, imp in zip(FEATURE_COLS, mdl.feature_importances_.tolist())}
    return {"importances": fi}