"""
HIS (Hospital Information System) Data Generator
Generates realistic medical data for Text-to-SQL testing.

Usage:
    python generate_data.py

Output:
    - database.sql: schema + INSERT statements
    - healthcare.db: SQLite database file
"""

import sqlite3
import random
import os
from datetime import datetime, timedelta
from faker import Faker

# Configuration
DB_PATH = os.path.join(os.path.dirname(__file__), 'healthcare.db')
SQL_OUTPUT_PATH = os.path.join(os.path.dirname(__file__), 'database.sql')
SCHEMA_PATH = os.path.join(os.path.dirname(__file__), 'schema.sql')

# Data scale
NUM_PATIENTS = 1000
NUM_DEPARTMENTS = 20
NUM_DOCTORS = 100
NUM_APPOINTMENTS = 7000  # 5000 medical records require ~7000 appointments with realistic completion rate
NUM_MEDICAL_RECORDS = 5000
NUM_PRESCRIPTIONS = 10000
NUM_PRESCRIPTION_ITEMS = 20000

# Seed for reproducibility
random.seed(42)
fake = Faker('en_US')
fake.seed_instance(42)

# Departments configuration
DEPARTMENTS = [
    ("Cardiology", "Heart and cardiovascular system", "Building A, 3F"),
    ("Neurology", "Brain and nervous system", "Building A, 4F"),
    ("Orthopedics", "Musculoskeletal system and bones", "Building B, 2F"),
    ("Pediatrics", "Children medical care", "Building C, 1F"),
    ("Oncology", "Cancer diagnosis and treatment", "Building D, 5F"),
    ("Dermatology", "Skin, hair and nail conditions", "Building A, 2F"),
    ("Gastroenterology", "Digestive system and liver", "Building A, 3F"),
    ("Pulmonology", "Respiratory and lung diseases", "Building A, 3F"),
    ("Nephrology", "Kidney and urinary system", "Building A, 4F"),
    ("Endocrinology", "Hormone and metabolic disorders", "Building A, 4F"),
    ("Ophthalmology", "Eye and vision care", "Building A, 2F"),
    ("Otolaryngology", "Ear, nose and throat", "Building A, 2F"),
    ("Stomatology", "Oral and dental care", "Building C, 2F"),
    ("Obstetrics", "Pregnancy and childbirth", "Building C, 3F"),
    ("Gynecology", "Female reproductive health", "Building C, 3F"),
    ("Emergency", "Urgent and emergency care", "Building E, 1F"),
    ("Radiology", "Medical imaging and diagnostics", "Building B, 1F"),
    ("Anesthesiology", "Anesthesia and pain management", "Building B, 3F"),
    ("Psychiatry", "Mental and behavioral health", "Building D, 2F"),
    ("Rehabilitation", "Physical therapy and recovery", "Building D, 1F"),
]

# Blood types
BLOOD_TYPES = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]

# Medical diagnoses
DIAGNOSES = {
    "Cardiology": ["Hypertension", "Coronary heart disease", "Arrhythmia", "Heart failure", "Myocardial infarction"],
    "Neurology": ["Migraine", "Epilepsy", "Cerebral infarction", "Insomnia", "Vertigo"],
    "Orthopedics": ["Fracture", "Osteoarthritis", "Lumbar disc herniation", "Osteoporosis", "Sprain"],
    "Pediatrics": ["Upper respiratory infection", "Fever", "Diarrhea", "Asthma", "Tonsillitis"],
    "Oncology": ["Lung cancer", "Breast cancer", "Gastric cancer", "Colorectal cancer", "Liver cancer"],
    "Dermatology": ["Eczema", "Acne", "Urticaria", "Psoriasis", "Fungal infection"],
    "Gastroenterology": ["Gastritis", "Gastroesophageal reflux", "Peptic ulcer", "Hepatitis", "Irritable bowel syndrome"],
    "Pulmonology": ["Pneumonia", "COPD", "Bronchitis", "Tuberculosis", "Pulmonary embolism"],
    "Nephrology": ["Chronic kidney disease", "Nephritis", "Urinary tract infection", "Kidney stones", "Proteinuria"],
    "Endocrinology": ["Diabetes mellitus", "Hyperthyroidism", "Hypothyroidism", "Obesity", "Diabetic ketoacidosis"],
    "Ophthalmology": ["Cataract", "Glaucoma", "Myopia", "Conjunctivitis", "Retinal detachment"],
    "Otolaryngology": ["Sinusitis", "Otitis media", "Tinnitus", "Allergic rhinitis", "Pharyngitis"],
    "Stomatology": ["Dental caries", "Periodontitis", "Toothache", "Gingivitis", "Wisdom tooth impaction"],
    "Obstetrics": ["Prenatal check", "Gestational diabetes", "Preeclampsia", "Postpartum check", "High-risk pregnancy"],
    "Gynecology": ["Cervicitis", "Ovarian cyst", "Menstrual disorder", "Endometriosis", "Uterine fibroids"],
    "Emergency": ["Chest pain", "Acute abdomen", "Trauma", "Heat stroke", "Food poisoning"],
    "Radiology": ["CT scan", "MRI review", "X-ray examination", "Ultrasound", "Mammography"],
    "Anesthesiology": ["Preoperative evaluation", "Postoperative pain", "Anesthesia consultation", "Chronic pain", "Epidural anesthesia"],
    "Psychiatry": ["Depression", "Anxiety disorder", "Schizophrenia", "Bipolar disorder", "Sleep disorder"],
    "Rehabilitation": ["Stroke rehabilitation", "Fracture rehabilitation", "Spinal cord injury", "Sports injury", "Arthritis rehabilitation"],
}

# Symptoms
SYMPTOMS = [
    "Fever", "Headache", "Chest pain", "Shortness of breath", "Nausea",
    "Vomiting", "Abdominal pain", "Dizziness", "Fatigue", "Cough",
    "Sore throat", "Joint pain", "Back pain", "Rash", "Itching",
    "Insomnia", "Loss of appetite", "Weight loss", "Palpitations", "Blurred vision"
]

# Treatments
TREATMENTS = [
    "Rest and observation", "Prescription medication", "Physical therapy", "Surgery recommended",
    "Lifestyle modification", "Dietary advice", "Follow-up in 2 weeks", "Blood test required",
    "Imaging examination", "Referral to specialist", "Intravenous therapy", "Oxygen therapy",
    "Rehabilitation exercise", "Medication adjustment", "Emergency intervention"
]

# Appointment reasons
APPOINTMENT_REASONS = [
    "Routine checkup", "Follow-up visit", "Prescription refill", "Acute illness", "Chronic disease management",
    "Postoperative follow-up", "Lab results review", "Annual physical", "Vaccination", "Health consultation"
]

# Medication names
MEDICATIONS = [
    ("Aspirin", 0.05, 0.15), ("Ibuprofen", 0.08, 0.25), ("Paracetamol", 0.03, 0.12),
    ("Amoxicillin", 0.10, 0.40), ("Metformin", 0.15, 0.50), ("Atorvastatin", 0.50, 1.50),
    ("Lisinopril", 0.30, 0.80), ("Omeprazole", 0.20, 0.60), ("Salbutamol", 0.10, 0.35),
    ("Cetirizine", 0.12, 0.35), ("Metoprolol", 0.25, 0.70), ("Amlodipine", 0.20, 0.55),
    ("Simvastatin", 0.40, 1.20), ("Losartan", 0.30, 0.90), ("Pantoprazole", 0.25, 0.75),
    ("Azithromycin", 0.50, 1.50), ("Levofloxacin", 0.60, 1.80), ("Ciprofloxacin", 0.50, 1.60),
    ("Fluconazole", 0.40, 1.20), ("Prednisone", 0.15, 0.45), ("Insulin", 2.00, 8.00),
    ("Warfarin", 0.30, 0.90), ("Clopidogrel", 0.80, 2.50), ("Diazepam", 0.10, 0.30),
    ("Gabapentin", 0.40, 1.20), ("Tramadol", 0.30, 0.90), ("Codeine", 0.50, 1.50),
    ("Hydrochlorothiazide", 0.10, 0.35), ("Furosemide", 0.08, 0.25), ("Spironolactone", 0.12, 0.40),
    ("Digoxin", 0.20, 0.60), ("Nitroglycerin", 0.15, 0.45), ("Ranitidine", 0.10, 0.30),
    ("Domperidone", 0.08, 0.25), ("Ondansetron", 0.25, 0.75), ("Bisoprolol", 0.30, 0.90),
    ("Carvedilol", 0.35, 1.00), ("Rosuvastatin", 0.60, 1.80), ("Esomeprazole", 0.30, 0.90),
    ("Montelukast", 0.40, 1.20), ("Budesonide", 0.50, 1.50), ("Fluticasone", 0.45, 1.35),
    ("Tiotropium", 1.00, 3.00), ("Formoterol", 0.80, 2.40), ("Salmeterol", 0.90, 2.70),
    ("Sitagliptin", 1.50, 4.50), ("Glimepiride", 0.30, 0.90), ("Gliclazide", 0.25, 0.75),
    ("Pioglitazone", 0.60, 1.80), ("Acarbose", 0.20, 0.60)
]

# Dosages, frequencies, durations
DOSAGES = ["100mg", "250mg", "500mg", "1g", "5mg", "10mg", "20mg", "50mg", "75mg", "200mg"]
FREQUENCIES = ["Once daily", "Twice daily", "Three times daily", "Every 6 hours", "Every 8 hours", "As needed"]
DURATIONS = ["3 days", "5 days", "7 days", "10 days", "14 days", "1 month", "2 months", "3 months"]
INSTRUCTIONS = [
    "Take after meals", "Take before meals", "Take with water", "Take before bedtime",
    "Take on an empty stomach", "Do not exceed recommended dose", "Complete full course",
    "Take with food to avoid stomach upset", "Avoid alcohol", "Monitor blood pressure"
]

# Date range: last 5 years
END_DATE = datetime.now()
START_DATE = END_DATE - timedelta(days=5*365)


def random_date(start, end):
    """Generate random date between start and end"""
    delta = end - start
    return start + timedelta(days=random.randint(0, delta.days))


def random_datetime(start, end):
    """Generate random datetime between start and end"""
    delta = end - start
    return start + timedelta(
        days=random.randint(0, delta.days),
        hours=random.randint(8, 18),
        minutes=random.randint(0, 59)
    )


def generate_departments():
    """Generate department records"""
    departments = []
    for i, (name, desc_cn, location) in enumerate(DEPARTMENTS, 1):
        departments.append({
            'department_id': i,
            'department_name': name,
            'description': f"Department of {name} - {desc_cn}",
            'location': location,
            'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        })
    return departments


def generate_patients(n):
    """Generate patient records"""
    patients = []
    for i in range(1, n + 1):
        gender = random.choice(["male", "female"])
        if gender == "male":
            name = fake.name_male()
        else:
            name = fake.name_female()
        
        # Age distribution: weighted towards older ages
        age = random.choices(
            range(1, 91),
            weights=[3 if a < 18 else (8 if a < 50 else 12) for a in range(1, 91)]
        )[0]
        
        dob = END_DATE - timedelta(days=age * 365 + random.randint(0, 364))
        
        patients.append({
            'patient_id': i,
            'full_name': name,
            'gender': gender,
            'date_of_birth': dob.strftime('%Y-%m-%d'),
            'phone': fake.phone_number(),
            'email': fake.email(),
            'address': fake.address(),
            'insurance_id': fake.unique.bothify(text='??########', letters='ABCDEFGHIJKLMNOPQRSTUVWXYZ'),
            'blood_type': random.choice(BLOOD_TYPES),
            'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        })
    return patients


def generate_doctors(n, departments):
    """Generate doctor records"""
    doctors = []
    
    # Title distribution affects salary
    titles = [
        ("Resident Physician", 50000, 80000),
        ("Attending Physician", 80000, 150000),
        ("Associate Chief Physician", 120000, 250000),
        ("Chief Physician", 200000, 500000)
    ]
    
    for i in range(1, n + 1):
        # Weight: more junior doctors
        selected = random.choices(
            titles, weights=[40, 35, 18, 7]
        )[0]
        
        dept = random.choice(departments)
        dept_name = dept['department_name']
        
        # Doctor's specialty matches department
        specialty = dept_name
        if dept_name in ["Cardiology", "Neurology", "Oncology", "Pulmonology"]:
            selected = random.choices(
                titles, weights=[20, 35, 28, 17]
            )[0]
        
        # Unpack title and salary range
        title, salary_min, salary_max = selected
        salary = round(random.uniform(salary_min, salary_max), 2)
        
        gender = random.choice(["male", "female"])
        if gender == "male":
            name = fake.name_male()
        else:
            name = fake.name_female()
        
        hire_date = random_date(START_DATE, END_DATE - timedelta(days=30))
        
        doctors.append({
            'doctor_id': i,
            'full_name': name,
            'email': fake.unique.email(),
            'phone': fake.phone_number(),
            'specialty': specialty,
            'department_id': dept['department_id'],
            'hire_date': hire_date.strftime('%Y-%m-%d'),
            'salary': salary,
            'status': random.choices(["active", "on_leave", "retired"], weights=[90, 7, 3])[0],
            'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        })
    return doctors


def generate_appointments(n, patients, doctors):
    """Generate appointment records"""
    appointments = []
    active_doctors = [d for d in doctors if d['status'] == 'active']
    
    for i in range(1, n + 1):
        patient = random.choice(patients)
        doctor = random.choice(active_doctors)
        
        appointment_date = random_datetime(START_DATE, END_DATE)
        
        # Status distribution: some completed, some cancelled, some no-show
        status = random.choices(
            ["completed", "scheduled", "cancelled", "no_show"],
            weights=[75, 10, 10, 5]
        )[0]
        
        appointments.append({
            'appointment_id': i,
            'patient_id': patient['patient_id'],
            'doctor_id': doctor['doctor_id'],
            'appointment_date': appointment_date.strftime('%Y-%m-%d %H:%M:%S'),
            'status': status,
            'reason': random.choice(APPOINTMENT_REASONS),
            'notes': fake.sentence() if random.random() > 0.7 else None,
            'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        })
    return appointments


def generate_medical_records(n, appointments, patients, doctors):
    """Generate medical records - one per completed appointment"""
    completed = [a for a in appointments if a['status'] == 'completed']
    records = []
    
    # Ensure we don't exceed available completed appointments
    n = min(n, len(completed))
    selected_appointments = random.sample(completed, n)
    
    doctor_map = {d['doctor_id']: d for d in doctors}
    
    for i, appointment in enumerate(selected_appointments, 1):
        doctor = doctor_map[appointment['doctor_id']]
        dept_name = None
        for d in DEPARTMENTS:
            if d[0] == doctor['specialty']:
                dept_name = d[0]
                break
        
        if not dept_name:
            dept_name = random.choice(list(DIAGNOSES.keys()))
        
        diagnosis = random.choice(DIAGNOSES[dept_name])
        symptoms = ', '.join(random.sample(SYMPTOMS, random.randint(1, 4)))
        treatment = random.choice(TREATMENTS)
        
        # Visit date same as appointment date
        visit_date = datetime.strptime(appointment['appointment_date'], '%Y-%m-%d %H:%M:%S').strftime('%Y-%m-%d')
        
        records.append({
            'record_id': i,
            'appointment_id': appointment['appointment_id'],
            'patient_id': appointment['patient_id'],
            'doctor_id': appointment['doctor_id'],
            'visit_date': visit_date,
            'diagnosis': diagnosis,
            'symptoms': symptoms,
            'treatment': treatment,
            'notes': fake.sentence() if random.random() > 0.6 else None,
            'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        })
    return records


def generate_prescriptions(n, records, patients, doctors):
    """Generate prescriptions linked to medical records"""
    # Some records have multiple prescriptions, some have none
    prescriptions = []
    
    # Create prescription count per record
    record_prescription_counts = []
    for record in records:
        # 70% of records have 1-2 prescriptions
        count = random.choices([0, 1, 2, 3], weights=[5, 60, 25, 10])[0]
        record_prescription_counts.extend([record['record_id']] * count)
    
    # Limit to n
    if len(record_prescription_counts) > n:
        record_prescription_counts = random.sample(record_prescription_counts, n)
    
    record_map = {r['record_id']: r for r in records}
    
    for i, record_id in enumerate(record_prescription_counts, 1):
        record = record_map[record_id]
        
        # Prescription date same or few days after visit date
        visit_dt = datetime.strptime(record['visit_date'], '%Y-%m-%d')
        prescription_date = visit_dt + timedelta(days=random.randint(0, 3))
        
        prescriptions.append({
            'prescription_id': i,
            'record_id': record_id,
            'patient_id': record['patient_id'],
            'doctor_id': record['doctor_id'],
            'prescription_date': prescription_date.strftime('%Y-%m-%d'),
            'diagnosis': record['diagnosis'],
            'notes': fake.sentence() if random.random() > 0.7 else None,
            'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        })
    return prescriptions


def generate_prescription_items(n, prescriptions):
    """Generate prescription items (medicines)"""
    items = []
    
    for i in range(1, n + 1):
        prescription = random.choice(prescriptions)
        medication, min_price, max_price = random.choice(MEDICATIONS)
        quantity = random.randint(1, 14)
        unit_price = round(random.uniform(min_price, max_price), 2)
        
        items.append({
            'item_id': i,
            'prescription_id': prescription['prescription_id'],
            'medication_name': medication,
            'dosage': random.choice(DOSAGES),
            'frequency': random.choice(FREQUENCIES),
            'duration': random.choice(DURATIONS),
            'quantity': quantity,
            'price': unit_price,
            'instructions': random.choice(INSTRUCTIONS)
        })
    return items


def insert_data(conn, table_name, data):
    """Insert data into SQLite table"""
    if not data:
        return
    
    columns = list(data[0].keys())
    placeholders = ', '.join(['?' for _ in columns])
    column_str = ', '.join(columns)
    
    sql = f"INSERT INTO {table_name} ({column_str}) VALUES ({placeholders})"
    values = [tuple(item.values()) for item in data]
    
    conn.executemany(sql, values)


def generate_sql_inserts(data, table_name):
    """Generate SQL INSERT statements"""
    if not data:
        return ""
    
    columns = list(data[0].keys())
    column_str = ', '.join(columns)
    
    lines = [f"-- Insert data into {table_name}"]
    
    for item in data:
        values = []
        for col in columns:
            val = item[col]
            if val is None:
                values.append('NULL')
            elif isinstance(val, (int, float)):
                values.append(str(val))
            else:
                # Escape single quotes
                escaped = str(val).replace("'", "''")
                values.append(f"'{escaped}'")
        
        lines.append(f"INSERT INTO {table_name} ({column_str}) VALUES ({', '.join(values)});")
    
    return '\n'.join(lines)


def create_database_and_sql():
    """Main function to generate database and SQL file"""
    print("Generating HIS data...")
    
    # Generate data
    departments = generate_departments()
    patients = generate_patients(NUM_PATIENTS)
    doctors = generate_doctors(NUM_DOCTORS, departments)
    appointments = generate_appointments(NUM_APPOINTMENTS, patients, doctors)
    medical_records = generate_medical_records(NUM_MEDICAL_RECORDS, appointments, patients, doctors)
    prescriptions = generate_prescriptions(NUM_PRESCRIPTIONS, medical_records, patients, doctors)
    prescription_items = generate_prescription_items(NUM_PRESCRIPTION_ITEMS, prescriptions)
    
    print(f"Generated: {len(departments)} departments, {len(patients)} patients, {len(doctors)} doctors, "
          f"{len(appointments)} appointments, {len(medical_records)} medical records, "
          f"{len(prescriptions)} prescriptions, {len(prescription_items)} prescription items")
    
    # Create SQLite database
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Read and execute schema
    with open(SCHEMA_PATH, 'r', encoding='utf-8') as f:
        schema_sql = f.read()
    cursor.executescript(schema_sql)
    
    # Insert data
    insert_data(conn, 'departments', departments)
    insert_data(conn, 'patients', patients)
    insert_data(conn, 'doctors', doctors)
    insert_data(conn, 'appointments', appointments)
    insert_data(conn, 'medical_records', medical_records)
    insert_data(conn, 'prescriptions', prescriptions)
    insert_data(conn, 'prescription_items', prescription_items)
    
    conn.commit()
    
    # Verify counts
    print("\nDatabase counts:")
    for table in ['departments', 'patients', 'doctors', 'appointments', 'medical_records', 'prescriptions', 'prescription_items']:
        cursor.execute(f"SELECT COUNT(*) FROM {table}")
        count = cursor.fetchone()[0]
        print(f"  {table}: {count}")
    
    conn.close()
    
    # Generate database.sql with schema and inserts
    print("\nGenerating database.sql...")
    
    with open(SCHEMA_PATH, 'r', encoding='utf-8') as f:
        schema_sql = f.read()
    
    insert_sql = []
    insert_sql.append(generate_sql_inserts(departments, 'departments'))
    insert_sql.append(generate_sql_inserts(patients, 'patients'))
    insert_sql.append(generate_sql_inserts(doctors, 'doctors'))
    insert_sql.append(generate_sql_inserts(appointments, 'appointments'))
    insert_sql.append(generate_sql_inserts(medical_records, 'medical_records'))
    insert_sql.append(generate_sql_inserts(prescriptions, 'prescriptions'))
    insert_sql.append(generate_sql_inserts(prescription_items, 'prescription_items'))
    
    with open(SQL_OUTPUT_PATH, 'w', encoding='utf-8') as f:
        f.write("-- HIS Database Schema and Data\n")
        f.write("-- Generated for Text-to-SQL testing\n\n")
        f.write(schema_sql)
        f.write("\n\n-- =====================================\n")
        f.write("-- INSERT DATA\n")
        f.write("-- =====================================\n\n")
        f.write('\n\n'.join(insert_sql))
    
    print(f"Database created: {DB_PATH}")
    print(f"SQL file created: {SQL_OUTPUT_PATH}")


if __name__ == "__main__":
    create_database_and_sql()
