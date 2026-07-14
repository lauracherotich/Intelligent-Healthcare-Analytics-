from flask import Flask, render_template, request, jsonify
import sqlite3
import pandas as pd
import numpy as np
import joblib
import os
import time

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = os.path.join(os.path.dirname(__file__), 'uploads')
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

WORKSPACE_DIR = r"c:\Users\HP\Desktop\HEALTHCARE ANALYTICS"
DB_PATH = os.path.join(WORKSPACE_DIR, "healthcare.db")
MONTHLY_CSV = os.path.join(WORKSPACE_DIR, "monthly_admissions.xls")

# Load models and encoders
print("Loading machine learning models and encoders...")
try:
    risk_model = joblib.load(os.path.join(WORKSPACE_DIR, "risk_prediction_model.pkl"))
    label_encoders = joblib.load(os.path.join(WORKSPACE_DIR, "label_encoders.pkl"))
    forecast_model = joblib.load(os.path.join(WORKSPACE_DIR, "forecast_model.pkl"))
    print("Models loaded successfully!")
except Exception as e:
    print(f"Error loading models: {e}")
    risk_model = None
    label_encoders = None
    forecast_model = None

# Column aliases for dataset upload module
COLUMN_ALIASES = {
    "patient_id": "Patient_ID", "id": "Patient_ID",
    "age": "Age", "gender": "Gender", "sex": "Gender",
    "ccsr_diagnosis_description": "Disease", "ccsr_diagnosis_code": "Diagnosis_Code",
    "diagnosis": "Disease", "disease": "Disease",
    "admission_date": "Admission_Date", "discharge_date": "Discharge_Date",
    "type_of_admission": "Admission_Type", "hospital_department": "Department",
    "facility_name": "Department", "apr_severity_of_illness_description": "apr_severity_of_illness_description",
    "apr_severity_of_illness_code": "apr_severity_of_illness_code",
    "treatment_cost": "Treatment_Cost", "total_costs": "total_costs",
    "risk_level": "Risk_Level", "length_of_stay": "Length_of_Stay"
}

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/api/filters", methods=["GET"])
def get_filters():
    """Returns lists of unique values for UI dropdown filters."""
    if not os.path.exists(DB_PATH):
        return jsonify({"error": "Database not initialized"}), 500
        
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # Fetch unique values
        genders = [row[0] for row in cursor.execute("SELECT DISTINCT Gender FROM patients WHERE Gender IS NOT NULL").fetchall()]
        age_groups = [row[0] for row in cursor.execute("SELECT DISTINCT age_group FROM patients WHERE age_group IS NOT NULL").fetchall()]
        severities = [row[0] for row in cursor.execute("SELECT DISTINCT apr_severity_of_illness_description FROM patients WHERE apr_severity_of_illness_description IS NOT NULL").fetchall()]
        
        # Get top 50 diseases for filter dropdown (since there could be hundreds)
        diseases = [row[0] for row in cursor.execute(
            "SELECT Disease, COUNT(*) as cnt FROM patients GROUP BY Disease ORDER BY cnt DESC LIMIT 50"
        ).fetchall()]
        
        conn.close()
        return jsonify({
            "genders": sorted(genders),
            "age_groups": sorted(age_groups),
            "severities": sorted(severities),
            "diseases": sorted(diseases)
        })
    except Exception as e:
        conn.close()
        return jsonify({"error": str(e)}), 500

@app.route("/api/stats", methods=["GET"])
def get_stats():
    """Computes descriptive and diagnostic statistics with dynamic filters."""
    if not os.path.exists(DB_PATH):
        return jsonify({"error": "Database not initialized"}), 500
        
    # Get filters from query params
    disease = request.args.get("disease")
    gender = request.args.get("gender")
    age_group = request.args.get("age_group")
    severity = request.args.get("severity")
    
    where_clauses = []
    params = []
    
    if disease:
        where_clauses.append("Disease = ?")
        params.append(disease)
    if gender:
        where_clauses.append("Gender = ?")
        params.append(gender)
    if age_group:
        where_clauses.append("age_group = ?")
        params.append(age_group)
    if severity:
        where_clauses.append("apr_severity_of_illness_description = ?")
        params.append(severity)
        
    where_sql = ""
    if where_clauses:
        where_sql = "WHERE " + " AND ".join(where_clauses)
        
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # 1. KPI cards
        total_patients = cursor.execute(f"SELECT COUNT(*) FROM patients {where_sql}", params).fetchone()[0]
        
        if total_patients == 0:
            conn.close()
            return jsonify({
                "kpis": {"total_patients": 0, "avg_stay": 0, "avg_cost": 0, "top_disease": "N/A"},
                "disease_dist": [], "gender_dist": [], "age_dist": [], "admission_types": [], "scatter_data": []
            })
            
        avg_stay = cursor.execute(f"SELECT AVG(Length_of_Stay) FROM patients {where_sql}", params).fetchone()[0] or 0
        avg_cost = cursor.execute(f"SELECT AVG(Treatment_Cost) FROM patients {where_sql}", params).fetchone()[0] or 0
        
        top_disease_row = cursor.execute(
            f"SELECT Disease, COUNT(*) as cnt FROM patients {where_sql} GROUP BY Disease ORDER BY cnt DESC LIMIT 1", 
            params
        ).fetchone()
        top_disease = top_disease_row[0] if top_disease_row else "N/A"
        
        # 2. Charts: Disease distribution (Top 10)
        disease_rows = cursor.execute(
            f"SELECT Disease, COUNT(*) as cnt FROM patients {where_sql} GROUP BY Disease ORDER BY cnt DESC LIMIT 10",
            params
        ).fetchall()
        disease_dist = [{"disease": row["Disease"], "count": row["cnt"]} for row in disease_rows]
        
        # 3. Charts: Gender distribution
        gender_rows = cursor.execute(
            f"SELECT Gender, COUNT(*) as cnt FROM patients {where_sql} GROUP BY Gender",
            params
        ).fetchall()
        gender_dist = [{"gender": row["Gender"], "count": row["cnt"]} for row in gender_rows]
        
        # 4. Charts: Age group distribution
        age_rows = cursor.execute(
            f"SELECT age_group, COUNT(*) as cnt FROM patients {where_sql} GROUP BY age_group",
            params
        ).fetchall()
        age_dist = [{"age_group": row["age_group"], "count": row["cnt"]} for row in age_rows]
        
        # 5. Charts: Admission Type distribution
        adm_rows = cursor.execute(
            f"SELECT Admission_Type, COUNT(*) as cnt FROM patients {where_sql} GROUP BY Admission_Type",
            params
        ).fetchall()
        admission_types = [{"admission_type": row["Admission_Type"], "count": row["cnt"]} for row in adm_rows]
        
        # 6. Diagnostic: Length of Stay vs Treatment Cost Scatter sample (500 points)
        scatter_rows = cursor.execute(
            f"SELECT Length_of_Stay, Treatment_Cost, Risk_Level FROM patients {where_sql} LIMIT 500",
            params
        ).fetchall()
        scatter_data = [{
            "stay": row["Length_of_Stay"], 
            "cost": round(row["Treatment_Cost"], 2), 
            "risk": row["Risk_Level"]
        } for row in scatter_rows]
        
        conn.close()
        
        return jsonify({
            "kpis": {
                "total_patients": total_patients,
                "avg_stay": round(avg_stay, 2),
                "avg_cost": round(avg_cost, 2),
                "top_disease": top_disease
            },
            "disease_dist": disease_dist,
            "gender_dist": gender_dist,
            "age_dist": age_dist,
            "admission_types": admission_types,
            "scatter_data": scatter_data
        })
        
    except Exception as e:
        conn.close()
        return jsonify({"error": str(e)}), 500

@app.route("/api/predict", methods=["POST"])
def predict_risk():
    """Predicts risk category for a patient using the pre-trained RF Classifier."""
    if not risk_model or not label_encoders:
        return jsonify({"error": "Predictive model not loaded. Check server logs."}), 500
        
    data = request.get_json()
    try:
        age_group = data.get("age_group")
        gender = data.get("Gender")
        treatment_cost = float(data.get("Treatment_Cost", 0))
        severity = data.get("apr_severity_of_illness_description")
        
        # Validate inputs
        if age_group not in label_encoders["age_group"].classes_:
            return jsonify({"error": f"Invalid age group. Must be one of {list(label_encoders['age_group'].classes_)}"}), 400
        if gender not in label_encoders["Gender"].classes_:
            return jsonify({"error": f"Invalid gender. Must be one of {list(label_encoders['Gender'].classes_)}"}), 400
        if severity not in label_encoders["apr_severity_of_illness_description"].classes_:
            return jsonify({"error": f"Invalid severity. Must be one of {list(label_encoders['apr_severity_of_illness_description'].classes_)}"}), 400
            
        # Encode values
        enc_age = label_encoders["age_group"].transform([age_group])[0]
        enc_gender = label_encoders["Gender"].transform([gender])[0]
        enc_severity = label_encoders["apr_severity_of_illness_description"].transform([severity])[0]
        
        # Feature vector: ['age_group', 'Gender', 'Treatment_Cost', 'apr_severity_of_illness_description']
        features = [[enc_age, enc_gender, treatment_cost, enc_severity]]
        
        prediction = risk_model.predict(features)[0]
        probabilities = risk_model.predict_proba(features)[0]
        
        # Classes: ['High', 'Low', 'Medium']
        classes = risk_model.classes_.tolist()
        prob_dict = {cls: round(float(prob) * 100, 2) for cls, prob in zip(classes, probabilities)}
        
        # Calculate feature importances
        importances = risk_model.feature_importances_
        feature_names = ["Age Group", "Gender", "Treatment Cost", "Severity of Illness"]
        importance_dict = {name: round(float(imp) * 100, 2) for name, imp in zip(feature_names, importances)}
        
        return jsonify({
            "prediction": prediction,
            "probabilities": prob_dict,
            "feature_importances": importance_dict
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/forecast", methods=["GET"])
def get_forecast():
    """Returns monthly historic admissions and forecasts for the next 6 periods (ARIMA + LR)."""
    if not os.path.exists(MONTHLY_CSV):
        return jsonify({"error": f"Monthly admissions file not found at {MONTHLY_CSV}"}), 500
        
    try:
        # Load monthly admissions
        df_monthly = pd.read_csv(MONTHLY_CSV)
        df_monthly["Period"] = pd.to_datetime(df_monthly["Period"])
        df_monthly.sort_values("Period", inplace=True)
        
        periods = df_monthly["Period"].dt.strftime("%Y-%m-%d").tolist()
        admissions = df_monthly["Admissions"].tolist()
        
        # Forecasting horizon: 6 months
        steps = 6
        last_date = df_monthly["Period"].max()
        future_dates = pd.date_range(start=last_date, periods=steps + 1, freq="MS")[1:]
        future_periods = future_dates.strftime("%Y-%m-%d").tolist()
        
        # 1. Linear Regression Forecast
        # Let's rebuild the linear regression from coefficients in forecast_model.pkl if available,
        # otherwise train dynamic LR.
        X = np.array(range(len(df_monthly))).reshape(-1, 1)
        y = df_monthly["Admissions"].values
        
        if forecast_model:
            future_X = np.array(range(len(df_monthly), len(df_monthly) + steps)).reshape(-1, 1)
            lr_pred = forecast_model.predict(future_X).tolist()
        else:
            from sklearn.linear_model import LinearRegression
            lr = LinearRegression()
            lr.fit(X, y)
            future_X = np.array(range(len(df_monthly), len(df_monthly) + steps)).reshape(-1, 1)
            lr_pred = lr.predict(future_X).tolist()
            
        lr_pred = [round(float(v), 1) for v in lr_pred]
        
        # 2. ARIMA Forecast with Graceful Fallback
        arima_pred = []
        arima_fitted_success = False
        
        try:
            from statsmodels.tsa.arima.model import ARIMA
            # fit dynamic ARIMA (1,1,1)
            model = ARIMA(y, order=(1, 1, 1))
            fit = model.fit()
            arima_pred = fit.forecast(steps=steps).tolist()
            arima_fitted_success = True
        except Exception as arima_err:
            print("ARIMA fitting error, executing fallback trend extrapolation:", arima_err)
            # Fallback: Simple Moving Average + Trend extrapolation
            last_val = y[-1]
            trend = np.mean(np.diff(y))
            arima_pred = [float(last_val + (i + 1) * trend) for i in range(steps)]
            
        arima_pred = [round(float(v), 1) for v in arima_pred]
        
        return jsonify({
            "historical_periods": periods,
            "historical_admissions": admissions,
            "forecast_periods": future_periods,
            "lr_forecast": lr_pred,
            "arima_forecast": arima_pred,
            "arima_success": arima_fitted_success
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/upload", methods=["POST"])
def upload_dataset():
    """Uploads a new healthcare dataset, cleans it, and updates the database & monthly admissions."""
    if 'file' not in request.files:
        return jsonify({"error": "No file uploaded"}), 400
        
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "Empty filename"}), 400
        
    if file:
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
        file.save(filepath)
        
        try:
            # Clean and process the uploaded dataset
            print(f"Cleaning uploaded dataset: {filepath}")
            df = pd.read_csv(filepath, low_memory=False)
            
            # Standardize columns
            df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]
            rename_map = {col: COLUMN_ALIASES[col] for col in df.columns if col in COLUMN_ALIASES}
            df.rename(columns=rename_map, inplace=True)
            
            # Drop unnecessary columns
            columns_to_drop = [
                "ccsr_procedure_code", "ccsr_procedure_description",
                "payment_typology_2", "payment_typology_3", 
                "birth_weight", "hospital_service_area", "hospital_county",
                "operating_certificate_number", "permanent_facility_id",
                "zip_code_-_3_digits", "apr_risk_of_mortality"
            ]
            drop_existing = [c for c in columns_to_drop if c in df.columns]
            df.drop(columns=drop_existing, inplace=True)
            
            # Handle missing values
            if "Age" in df.columns:
                df["Age"].fillna(df["Age"].median(), inplace=True)
            if "Disease" in df.columns:
                df["Disease"].fillna("Unknown", inplace=True)
            if "Gender" in df.columns:
                df["Gender"].fillna(df["Gender"].mode()[0], inplace=True)
                
            for col in df.columns:
                if df[col].dtype in ["float64", "int64"]:
                    df[col].fillna(df[col].median(), inplace=True)
                else:
                    if df[col].isna().any():
                        mode = df[col].mode()
                        if not mode.empty:
                            df[col].fillna(mode[0], inplace=True)
            
            # Clean Dates
            for date_col in ["Admission_Date", "Discharge_Date"]:
                if date_col in df.columns:
                    df[date_col] = pd.to_datetime(df[date_col], errors="coerce")
            
            if "Length_of_Stay" not in df.columns and {"Admission_Date", "Discharge_Date"}.issubset(df.columns):
                df["Length_of_Stay"] = (df["Discharge_Date"] - df["Admission_Date"]).dt.days
                df["Length_of_Stay"] = df["Length_of_Stay"].clip(lower=0)
            elif "Length_of_Stay" in df.columns:
                df["Length_of_Stay"] = df["Length_of_Stay"].astype(str).str.extract(r'(\d+)', expand=False).astype(float)
                
            # Remove Outliers
            if "Length_of_Stay" in df.columns:
                q1 = df["Length_of_Stay"].quantile(0.25)
                q3 = df["Length_of_Stay"].quantile(0.75)
                iqr = q3 - q1
                lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
                df = df[(df["Length_of_Stay"] >= lower) & (df["Length_of_Stay"] <= upper)]
                
            # Simulate or clean Treatment_Cost
            if "Treatment_Cost" not in df.columns:
                rng = np.random.default_rng(42)
                los = df["Length_of_Stay"] if "Length_of_Stay" in df.columns else pd.Series(rng.integers(1, 15, len(df)))
                age = df["Age"] if "Age" in df.columns else pd.Series(rng.integers(1, 90, len(df)))
                df["Treatment_Cost"] = (
                    los.fillna(los.median()) * rng.normal(500, 100, len(df))
                    + age.fillna(age.median()) * rng.normal(20, 5, len(df))
                    + rng.normal(200, 50, len(df))
                ).round(2).clip(lower=50)
            else:
                df["Treatment_Cost"] = df["Treatment_Cost"].astype(str).str.replace(",", "", regex=False).astype(float)
                
            # Derive Risk_Level
            if "Risk_Level" not in df.columns and "Length_of_Stay" in df.columns:
                df["Risk_Level"] = pd.qcut(
                    df["Length_of_Stay"].rank(method="first"),
                    q=3,
                    labels=["Low", "Medium", "High"]
                )
                
            # SQLite Import
            conn = get_db_connection()
            cursor = conn.cursor()
            
            # Drop old table and write clean data
            cursor.execute("DROP TABLE IF EXISTS patients")
            df.to_sql('patients', conn, if_exists='append', index=False)
            
            # Recreate indices
            cursor.execute("CREATE INDEX idx_patients_disease ON patients(Disease);")
            cursor.execute("CREATE INDEX idx_patients_gender ON patients(Gender);")
            cursor.execute("CREATE INDEX idx_patients_age_group ON patients(age_group);")
            cursor.execute("CREATE INDEX idx_patients_risk ON patients(Risk_Level);")
            cursor.execute("CREATE INDEX idx_patients_severity ON patients(apr_severity_of_illness_description);")
            cursor.execute("CREATE INDEX idx_patients_admission_type ON patients(Admission_Type);")
            conn.commit()
            
            # Generate simulated monthly_admissions if dates exist
            if "Admission_Date" in df.columns:
                df["Month_Str"] = df["Admission_Date"].dt.strftime("%Y-%m-01")
                monthly_counts = df.groupby("Month_Str").size().reset_index()
                monthly_counts.columns = ["Period", "Admissions"]
                monthly_counts.to_csv(MONTHLY_CSV, index=False)
                
            conn.close()
            os.remove(filepath)
            
            return jsonify({
                "message": "Dataset successfully uploaded, cleaned, and database re-initialized!",
                "rows_imported": len(df)
            })
        except Exception as e:
            if os.path.exists(filepath):
                os.remove(filepath)
            return jsonify({"error": f"Error cleaning dataset: {str(e)}"}), 500
            
    return jsonify({"error": "File processing failed"}), 400

if __name__ == "__main__":
    import webbrowser
    import threading
    
    def open_browser():
        time.sleep(2.0)  # Wait for models to load and server to start
        webbrowser.open("http://127.0.0.1:5000")

    # Only open browser in the main Werkzeug reloader process to avoid duplicate tabs
    if os.environ.get("WERKZEUG_RUN_MAIN") == "true":
        threading.Thread(target=open_browser, daemon=True).start()
        
    app.run(debug=True, port=5000)

