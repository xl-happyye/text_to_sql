-- Sample data for Healthcare Database

-- Insert departments
INSERT INTO departments (department_id, department_name, description, location) VALUES
(1, 'Cardiology', 'Heart and cardiovascular system treatment', 'Building A, Floor 2'),
(2, 'Neurology', 'Brain and nervous system disorders', 'Building A, Floor 3'),
(3, 'Orthopedics', 'Musculoskeletal system and bones', 'Building B, Floor 1'),
(4, 'Pediatrics', 'Children medical care', 'Building C, Floor 1'),
(5, 'General Medicine', 'Primary care and general health', 'Building A, Floor 1');

-- Insert doctors
INSERT INTO doctors (doctor_id, first_name, last_name, email, phone, specialty, department_id, hire_date, salary, status) VALUES
(1, 'John', 'Smith', 'john.smith@hospital.com', '555-0101', 'Cardiologist', 1, '2020-01-15', 150000.00, 'active'),
(2, 'Sarah', 'Johnson', 'sarah.johnson@hospital.com', '555-0102', 'Neurologist', 2, '2019-03-20', 145000.00, 'active'),
(3, 'Michael', 'Williams', 'michael.williams@hospital.com', '555-0103', 'Orthopedic Surgeon', 3, '2021-06-10', 160000.00, 'active'),
(4, 'Emily', 'Brown', 'emily.brown@hospital.com', '555-0104', 'Pediatrician', 4, '2020-09-01', 130000.00, 'active'),
(5, 'David', 'Davis', 'david.davis@hospital.com', '555-0105', 'General Practitioner', 5, '2018-11-15', 120000.00, 'active'),
(6, 'Lisa', 'Miller', 'lisa.miller@hospital.com', '555-0106', 'Cardiologist', 1, '2022-02-28', 148000.00, 'active'),
(7, 'Robert', 'Wilson', 'robert.wilson@hospital.com', '555-0107', 'Neurologist', 2, '2021-07-15', 142000.00, 'active');

-- Insert patients
INSERT INTO patients (patient_id, first_name, last_name, date_of_birth, gender, email, phone, address, insurance_id, blood_type) VALUES
(1, 'James', 'Anderson', '1985-03-15', 'male', 'james.anderson@email.com', '555-1001', '123 Main St, City', 'INS001', 'A+'),
(2, 'Maria', 'Garcia', '1990-07-22', 'female', 'maria.garcia@email.com', '555-1002', '456 Oak Ave, Town', 'INS002', 'B+'),
(3, 'Robert', 'Taylor', '1978-11-08', 'male', 'robert.taylor@email.com', '555-1003', '789 Pine Rd, Village', 'INS003', 'O-'),
(4, 'Jennifer', 'Martinez', '1995-05-30', 'female', 'jennifer.martinez@email.com', '555-1004', '321 Elm St, City', 'INS004', 'AB+'),
(5, 'William', 'Hernandez', '1982-09-12', 'male', 'william.hernandez@email.com', '555-1005', '654 Maple Dr, Town', 'INS005', 'A-'),
(6, 'Sophia', 'Lopez', '1988-01-25', 'female', 'sophia.lopez@email.com', '555-1006', '987 Cedar Ln, Village', 'INS006', 'B-'),
(7, 'Daniel', 'Gonzalez', '1992-04-18', 'male', 'daniel.gonzalez@email.com', '555-1007', '147 Birch Blvd, City', 'INS007', 'O+'),
(8, 'Olivia', 'Rodriguez', '1997-08-09', 'female', 'olivia.rodriguez@email.com', '555-1008', '258 Spruce Way, Town', 'INS008', 'A+'),
(9, 'Christopher', 'Perez', '1980-12-03', 'male', 'christopher.perez@email.com', '555-1009', '369 Willow Cir, Village', 'INS009', 'B+'),
(10, 'Emma', 'Sanchez', '1993-06-20', 'female', 'emma.sanchez@email.com', '555-1010', '741 Aspen Pl, City', 'INS010', 'O-');

-- Insert medical records
INSERT INTO medical_records (record_id, patient_id, doctor_id, visit_date, diagnosis, symptoms, treatment, notes) VALUES
(1, 1, 1, '2024-01-15', 'Hypertension', 'Headache, dizziness, elevated blood pressure', 'Prescribed ACE inhibitors, lifestyle modifications', 'Follow up in 2 weeks'),
(2, 2, 2, '2024-01-20', 'Migraine', 'Severe headache, nausea, light sensitivity', 'Prescribed triptans, recommended rest', 'Patient to keep headache diary'),
(3, 3, 3, '2024-02-05', 'Knee osteoarthritis', 'Joint pain, stiffness, reduced mobility', 'Physical therapy, anti-inflammatory medication', 'Consider surgery if no improvement'),
(4, 4, 4, '2024-02-10', 'Asthma', 'Wheezing, shortness of breath, chest tightness', 'Inhaler prescribed, allergy testing recommended', 'Monitor peak flow daily'),
(5, 5, 5, '2024-02-15', 'Type 2 Diabetes', 'Increased thirst, frequent urination, fatigue', 'Metformin prescribed, diet and exercise plan', 'Regular blood sugar monitoring'),
(6, 6, 1, '2024-03-01', 'Arrhythmia', 'Irregular heartbeat, palpitations', 'Beta blockers prescribed, ECG monitoring', 'Avoid caffeine and stress'),
(7, 7, 2, '2024-03-10', 'Epilepsy', 'Seizures, loss of consciousness', 'Anticonvulsant medication, EEG scheduled', 'Driving restrictions discussed'),
(8, 8, 4, '2024-03-20', 'Allergic rhinitis', 'Sneezing, runny nose, itchy eyes', 'Antihistamines, nasal spray', 'Identify and avoid allergens'),
(9, 9, 3, '2024-04-01', 'Lower back pain', 'Back pain, muscle spasms', 'Pain medication, physical therapy', 'MRI if pain persists'),
(10, 10, 5, '2024-04-15', 'Gastroenteritis', 'Nausea, vomiting, diarrhea', 'Fluid replacement, rest, bland diet', 'Monitor for dehydration');

-- Insert appointments
INSERT INTO appointments (appointment_id, patient_id, doctor_id, appointment_date, status, reason, notes) VALUES
(1, 1, 1, '2024-01-15 09:00:00', 'completed', 'Follow-up for hypertension', 'Blood pressure improved'),
(2, 2, 2, '2024-01-20 10:30:00', 'completed', 'Migraine consultation', 'New symptoms reported'),
(3, 3, 3, '2024-02-05 14:00:00', 'completed', 'Orthopedic evaluation', 'X-rays taken'),
(4, 4, 4, '2024-02-10 11:00:00', 'completed', 'Asthma check-up', 'Inhaler technique reviewed'),
(5, 5, 5, '2024-02-15 15:30:00', 'completed', 'Diabetes management', 'Diet plan discussed'),
(6, 1, 1, '2024-02-29 09:00:00', 'completed', 'Hypertension follow-up', 'Medication adjusted'),
(7, 6, 1, '2024-03-01 10:00:00', 'completed', 'Cardiac evaluation', 'ECG performed'),
(8, 7, 2, '2024-03-10 11:30:00', 'completed', 'Neurology consultation', 'Seizure history reviewed'),
(9, 8, 4, '2024-03-20 14:00:00', 'completed', 'Allergy consultation', 'Skin test scheduled'),
(10, 9, 3, '2024-04-01 09:30:00', 'completed', 'Back pain evaluation', 'Physical therapy recommended'),
(11, 10, 5, '2024-04-15 16:00:00', 'completed', 'Stomach issues', 'Recovery progress good'),
(12, 2, 2, '2024-05-01 10:00:00', 'scheduled', 'Migraine follow-up', 'Check medication effectiveness'),
(13, 4, 4, '2024-05-05 11:00:00', 'scheduled', 'Asthma review', 'Seasonal allergy check'),
(14, 5, 5, '2024-05-10 15:00:00', 'scheduled', 'Diabetes check-up', 'HbA1c test'),
(15, 1, 1, '2024-05-15 09:00:00', 'scheduled', 'Cardiac check-up', 'Regular monitoring');

-- Insert prescriptions
INSERT INTO prescriptions (prescription_id, patient_id, doctor_id, prescription_date, diagnosis, notes) VALUES
(1, 1, 1, '2024-01-15', 'Hypertension', 'Take with food'),
(2, 2, 2, '2024-01-20', 'Migraine', 'Take at onset of symptoms'),
(3, 3, 3, '2024-02-05', 'Knee osteoarthritis', 'Take after meals'),
(4, 4, 4, '2024-02-10', 'Asthma', 'Use as needed'),
(5, 5, 5, '2024-02-15', 'Type 2 Diabetes', 'Take with breakfast'),
(6, 6, 1, '2024-03-01', 'Arrhythmia', 'Do not skip doses'),
(7, 7, 2, '2024-03-10', 'Epilepsy', 'Take at same time daily'),
(8, 8, 4, '2024-03-20', 'Allergic rhinitis', 'May cause drowsiness');

-- Insert prescription items
INSERT INTO prescription_items (item_id, prescription_id, medication_name, dosage, frequency, duration, quantity, instructions) VALUES
(1, 1, 'Lisinopril', '10mg', 'Once daily', '30 days', 30, 'Take in the morning'),
(2, 2, 'Sumatriptan', '50mg', 'As needed', '10 doses', 10, 'Maximum 200mg per day'),
(3, 3, 'Ibuprofen', '400mg', 'Three times daily', '14 days', 42, 'Take with food'),
(4, 3, 'Physical Therapy', 'N/A', 'Twice weekly', '4 weeks', 8, 'Sessions with therapist'),
(5, 4, 'Albuterol Inhaler', '100mcg', 'As needed', '30 days', 1, '2 puffs as needed'),
(6, 4, 'Fluticasone', '50mcg', 'Twice daily', '30 days', 1, 'Nasal spray'),
(7, 5, 'Metformin', '500mg', 'Twice daily', '30 days', 60, 'Take with meals'),
(8, 6, 'Metoprolol', '25mg', 'Once daily', '30 days', 30, 'Take at bedtime'),
(9, 7, 'Levetiracetam', '500mg', 'Twice daily', '30 days', 60, 'Do not stop abruptly'),
(10, 8, 'Cetirizine', '10mg', 'Once daily', '30 days', 30, 'May take with or without food'),
(11, 8, 'Fluticasone Nasal Spray', '50mcg', 'Once daily', '30 days', 1, 'One spray per nostril');
