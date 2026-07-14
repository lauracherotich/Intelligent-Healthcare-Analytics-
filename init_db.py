import pandas as pd
import sqlite3
import os
import time

csv_path = r"c:\Users\HP\Desktop\HEALTHCARE ANALYTICS\cleaned_healthcare_data .xls"
db_path = r"c:\Users\HP\Desktop\HEALTHCARE ANALYTICS\healthcare.db"

def init_database():
    print("Starting database initialization...")
    start_time = time.time()
    
    if not os.path.exists(csv_path):
        print(f"Error: CSV file not found at {csv_path}")
        return
        
    # Remove existing db if any to start fresh
    if os.path.exists(db_path):
        print("Removing existing database to re-import...")
        os.remove(db_path)
        
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Read CSV in chunks and append to SQLite
    chunk_size = 100000
    total_rows = 0
    
    print("Reading CSV and importing to SQLite in chunks...")
    for chunk in pd.read_csv(csv_path, chunksize=chunk_size, low_memory=False):
        # Strip string columns to avoid whitespace issues
        for col in chunk.select_dtypes(include=['object']).columns:
            chunk[col] = chunk[col].astype(str).str.strip()
            
        chunk.to_sql('patients', conn, if_exists='append', index=False)
        total_rows += len(chunk)
        print(f"Imported {total_rows} rows...")
        
    print("Creating indices to optimize query performance...")
    # Add indexes for columns used in filters/aggregates
    cursor.execute("CREATE INDEX idx_patients_disease ON patients(Disease);")
    cursor.execute("CREATE INDEX idx_patients_gender ON patients(Gender);")
    cursor.execute("CREATE INDEX idx_patients_age_group ON patients(age_group);")
    cursor.execute("CREATE INDEX idx_patients_risk ON patients(Risk_Level);")
    cursor.execute("CREATE INDEX idx_patients_severity ON patients(apr_severity_of_illness_description);")
    cursor.execute("CREATE INDEX idx_patients_admission_type ON patients(Admission_Type);")
    
    conn.commit()
    conn.close()
    
    elapsed = time.time() - start_time
    print(f"Database initialization complete! Imported {total_rows} rows in {elapsed:.2f} seconds.")

if __name__ == "__main__":
    init_database()
