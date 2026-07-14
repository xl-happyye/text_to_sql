"""
Verify database integrity and run sample queries
"""

import sqlite3

conn = sqlite3.connect('healthcare.db')
cursor = conn.cursor()

# Count tables
tables = ['departments', 'patients', 'doctors', 'appointments', 
          'medical_records', 'prescriptions', 'prescription_items']
print("=== Table Counts ===")
for table in tables:
    cursor.execute(f"SELECT COUNT(*) FROM {table}")
    print(f"{table}: {cursor.fetchone()[0]}")

# Check appointment status distribution
print("\n=== Appointment Status Distribution ===")
cursor.execute("SELECT status, COUNT(*) FROM appointments GROUP BY status")
for row in cursor.fetchall():
    print(f"  {row[0]}: {row[1]}")

# Sample departments
print("\n=== Sample Departments ===")
cursor.execute("SELECT department_name FROM departments LIMIT 5")
for row in cursor.fetchall():
    print(f"  {row[0]}")

# Doctors by department
print("\n=== Doctors by Department (Top 5) ===")
cursor.execute('''
    SELECT dept.department_name, COUNT(*) as cnt
    FROM doctors d
    JOIN departments dept ON d.department_id = dept.department_id
    GROUP BY dept.department_name
    ORDER BY cnt DESC
    LIMIT 5
''')
for row in cursor.fetchall():
    print(f"  {row[0]}: {row[1]}")

# Test complex query: top doctors by prescription amount
print("\n=== Top 5 Doctors by Prescription Amount ===")
cursor.execute('''
    SELECT d.full_name, dept.department_name, ROUND(SUM(pi.price * pi.quantity), 2) as total
    FROM doctors d
    JOIN prescriptions p ON d.doctor_id = p.doctor_id
    JOIN prescription_items pi ON p.prescription_id = pi.prescription_id
    JOIN departments dept ON d.department_id = dept.department_id
    GROUP BY d.doctor_id
    ORDER BY total DESC
    LIMIT 5
''')
for row in cursor.fetchall():
    print(f"  {row[0]} ({row[1]}): {row[2]}")

# Check foreign key integrity
print("\n=== Foreign Key Integrity ===")
cursor.execute('''
    SELECT COUNT(*) FROM medical_records mr
    LEFT JOIN appointments a ON mr.appointment_id = a.appointment_id
    WHERE a.appointment_id IS NULL
''')
print(f"Orphan medical_records: {cursor.fetchone()[0]}")

cursor.execute('''
    SELECT COUNT(*) FROM prescriptions p
    LEFT JOIN medical_records mr ON p.record_id = mr.record_id
    WHERE mr.record_id IS NULL
''')
print(f"Orphan prescriptions: {cursor.fetchone()[0]}")

cursor.execute('''
    SELECT COUNT(*) FROM prescription_items pi
    LEFT JOIN prescriptions p ON pi.prescription_id = p.prescription_id
    WHERE p.prescription_id IS NULL
''')
print(f"Orphan prescription_items: {cursor.fetchone()[0]}")

conn.close()
print("\nVerification complete!")
