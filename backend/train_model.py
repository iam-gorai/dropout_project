"""
Train dropout-prediction model on REAL student data (dropout_dataset.csv).
Replaces the old synthetic-data version.

Run:  python train_model.py
Saves: ../model/dropout_model.pkl  (+ metadata)
"""
import os
import json
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import (
    accuracy_score, roc_auc_score, classification_report, confusion_matrix
)

# ---------------------------------------------------------------- paths
DATA_PATH  = "dropout_dataset.csv"          # CSV in the same folder
MODEL_DIR  = "../model"
MODEL_PATH = os.path.join(MODEL_DIR, "dropout_model.pkl")
META_PATH  = os.path.join(MODEL_DIR, "model_meta.json")

# Columns the model learns from (identifiers + target are excluded)
FEATURE_COLS = [
    "class", "gender", "age", "attendance_pct", "avg_exam_score",
    "ever_failed", "times_failed", "financial_stress", "distance_km",
    "num_siblings", "has_siblings", "parents_alive_status", "mother_edu_years",
]
TARGET_COL = "dropped_out"


def load_data(path):
    df = pd.read_csv(path)
    print(f"Loaded {len(df)} students, {df.shape[1]} columns")

    # Encode gender M/F -> 1/0 (works across pandas versions)
    if not pd.api.types.is_numeric_dtype(df["gender"]):
        df["gender"] = df["gender"].map({"M": 1, "F": 0}).fillna(0).astype(int)

    X = df[FEATURE_COLS].copy()
    y = df[TARGET_COL].astype(int)
    return X, y


def main():
    print("=" * 55)
    print("  Dropout Risk — Model Training (real data)")
    print("=" * 55)

    X, y = load_data(DATA_PATH)
    print(f"Dropout rate: {y.mean()*100:.1f}%  "
          f"(stay={int((y==0).sum())}, dropout={int((y==1).sum())})")

    # 80 / 20 split, keep class ratio in both sets
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, random_state=42, stratify=y
    )

    model = RandomForestClassifier(
        n_estimators=300,
        max_depth=10,
        min_samples_leaf=4,
        class_weight="balanced",
        random_state=42,
        n_jobs=-1,
    )
    model.fit(X_train, y_train)

    # ---------- evaluation ----------
    preds  = model.predict(X_test)
    probas = model.predict_proba(X_test)[:, 1]

    acc = accuracy_score(y_test, preds)
    auc = roc_auc_score(y_test, probas)
    cv  = cross_val_score(model, X, y, cv=5, scoring="roc_auc")

    print("\n----------------- RESULTS -----------------")
    print(f"Test accuracy : {acc*100:.1f}%")
    print(f"Test ROC-AUC  : {auc:.3f}")
    print(f"5-fold CV AUC : {cv.mean():.3f}  (+/- {cv.std():.3f})")

    print("\nConfusion matrix (rows=actual, cols=predicted):")
    cm = confusion_matrix(y_test, preds)
    print(f"            pred_stay  pred_drop")
    print(f"  stay        {cm[0,0]:5d}     {cm[0,1]:5d}")
    print(f"  dropout     {cm[1,0]:5d}     {cm[1,1]:5d}")

    print("\nClassification report:")
    print(classification_report(y_test, preds,
          target_names=["stay", "dropout"]))

    print("Feature importance (high -> low):")
    imp = sorted(zip(FEATURE_COLS, model.feature_importances_),
                 key=lambda t: t[1], reverse=True)
    for name, val in imp:
        bar = "#" * int(val * 100)
        print(f"  {name:22s} {val*100:5.1f}%  {bar}")

    # ---------- save ----------
    os.makedirs(MODEL_DIR, exist_ok=True)
    joblib.dump(model, MODEL_PATH)

    meta = {
        "feature_cols": FEATURE_COLS,
        "target": TARGET_COL,
        "n_samples": int(len(X)),
        "test_accuracy": round(float(acc), 4),
        "test_roc_auc": round(float(auc), 4),
        "cv_roc_auc": round(float(cv.mean()), 4),
        "feature_importance": {k: round(float(v), 4) for k, v in imp},
        "gender_encoding": {"M": 1, "F": 0},
    }
    with open(META_PATH, "w") as f:
        json.dump(meta, f, indent=2)

    print(f"\nModel saved  -> {MODEL_PATH}")
    print(f"Metadata     -> {META_PATH}")
    print("Done.")


if __name__ == "__main__":
    main()