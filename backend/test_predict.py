import pandas as pd
import numpy as np
import joblib
import os

# Load model
model = joblib.load(r"C:\Users\shubh\dropout_project\model\dropout_model.pkl")

# Sample test data — 8 students
X_test = pd.DataFrame({
    "attendance_pct":            [45.0, 82.0, 31.0, 76.0, 58.0, 91.0, 22.0, 67.0],
    "distance_km":               [8.5,  2.1,  11.2, 1.8,  6.3,  0.9,  13.5, 4.2],
    "exam_score_avg":            [32.0, 74.0, 28.0, 68.0, 45.0, 85.0, 19.0, 55.0],
    "monthly_income":            [3500, 12000,2800, 9500, 5000, 15000,2200, 6500],
    "family_size":               [8,    4,    10,   5,    7,    3,    11,   6   ],
    "prev_failures":             [3,    0,    4,    0,    2,    0,    3,    1   ],
    "has_both_parents":          [0,    1,    0,    1,    1,    1,    0,    1   ],
    "has_elder_sibling_dropout": [1,    0,    1,    0,    1,    0,    1,    0   ],
    "mid_day_meal":              [1,    1,    0,    1,    1,    1,    0,    1   ],
    "child_labour":              [1,    0,    1,    0,    1,    0,    1,    0   ],
    "gender_encoded":            [0,    1,    0,    1,    0,    1,    0,    1   ],
    "category_encoded":          [2,    1,    2,    0,    3,    1,    2,    0   ],
})

student_ids = [
    "JH10023", "JH10045", "JH10067",
    "JH10089", "JH10112", "JH10134",
    "JH10156", "JH10178"
]

# Predict
preds  = model.predict(X_test)
probas = model.predict_proba(X_test)[:,1]

# Risk level
def risk(p):
    if p >= 0.65: return "HIGH"
    elif p >= 0.35: return "MEDIUM"
    else: return "LOW"

print("\n" + "="*65)
print(f"{'Student ID':<12} {'Probability':>12} {'Prediction':>12} {'Risk Level':>12}")
print("="*65)
for sid, pred, prob in zip(student_ids, preds, probas):
    label = "Dropout" if pred == 1 else "No Dropout"
    print(f"{sid:<12} {prob:>11.4f}  {label:>12}  {risk(prob):>10}")
print("="*65)

print(f"\npreds  = {list(preds)}")
print(f"probas = {[round(p,4) for p in probas]}")