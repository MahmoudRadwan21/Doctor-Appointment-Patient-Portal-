
USE ClinicDB;
GO

INSERT INTO specialties (name_en, name_ar)
SELECT v.name_en, v.name_ar
FROM (VALUES
  (N'Cardiology',   N'القلب'),
  (N'Dermatology',  N'الجلدية'),
  (N'ENT',          N'الأنف والأذن والحنجرة'),
  (N'Neurology',    N'المخ والأعصاب'),
  (N'Orthopedics',  N'العظام'),
  (N'Pediatrics',   N'الأطفال'),
  (N'Psychiatry',   N'الطب النفسي'),
  (N'Ophthalmology',N'العيون')
) AS v(name_en, name_ar)
WHERE NOT EXISTS (SELECT 1 FROM specialties s WHERE s.name_en = v.name_en);
GO


INSERT INTO users (full_name, email, password_hash, role, preferred_language, must_change_password)
SELECT v.full_name, v.email, v.pw, v.role, 'en', 0
FROM (VALUES
  (N'System Admin',      N'admin@clinic.com',    'pbkdf2:sha256:1000000$ZoBWFvB2MAhISfak$b6e8230ed3cc243857d6cf6e8a1c0601490100597d181eed54f6f49753aba765',   'admin'),
  (N'Reception Desk',    N'recep@clinic.com',    'pbkdf2:sha256:1000000$9939hLVm5S9XAmHk$de00a1ef100147310456460ae921bea50312554d34116d05e64a283b57269299',   'receptionist'),
  (N'Dr. Ahmed Hassan',  N'ahmed@clinic.com',    'pbkdf2:sha256:1000000$41HUNVMyk8haKaTr$162d0e7f33e71b2e8fd2d16745a95c36a7d7e7cae4700b389c26697ba26333d6',  'doctor'),
  (N'Dr. Mona Samir',    N'mona@clinic.com',     'pbkdf2:sha256:1000000$41HUNVMyk8haKaTr$162d0e7f33e71b2e8fd2d16745a95c36a7d7e7cae4700b389c26697ba26333d6',  'doctor'),
  (N'Dr. Karim Adel',    N'karim@clinic.com',    'pbkdf2:sha256:1000000$41HUNVMyk8haKaTr$162d0e7f33e71b2e8fd2d16745a95c36a7d7e7cae4700b389c26697ba26333d6',  'doctor'),
  (N'Dr. Laila Nabil',   N'laila@clinic.com',    'pbkdf2:sha256:1000000$41HUNVMyk8haKaTr$162d0e7f33e71b2e8fd2d16745a95c36a7d7e7cae4700b389c26697ba26333d6',  'doctor'),
  (N'Dr. Omar Fathy',    N'omar@clinic.com',     'pbkdf2:sha256:1000000$41HUNVMyk8haKaTr$162d0e7f33e71b2e8fd2d16745a95c36a7d7e7cae4700b389c26697ba26333d6',  'doctor'),
  (N'Dr. Heba Youssef',  N'heba@clinic.com',     'pbkdf2:sha256:1000000$41HUNVMyk8haKaTr$162d0e7f33e71b2e8fd2d16745a95c36a7d7e7cae4700b389c26697ba26333d6',  'doctor'),
  (N'Sara Ali',          N'patient1@clinic.com', 'pbkdf2:sha256:1000000$qysLxGfz2zmWYbRj$01b51a45ba99fa9fd20be4c8f8f11fefcbb49eba790d5a694fc3342215fa2655', 'patient')
) AS v(full_name, email, pw, role)
WHERE NOT EXISTS (SELECT 1 FROM users u WHERE u.email = v.email);
GO


INSERT INTO doctors (user_id, specialty_id, bio)
SELECT u.user_id, s.specialty_id, v.bio
FROM (VALUES
  (N'ahmed@clinic.com', N'Cardiology', N'Consultant cardiologist, 12 years of experience in heart failure.'),
  (N'mona@clinic.com',  N'Cardiology', N'Specialist in echocardiography and preventive cardiology.'),
  (N'karim@clinic.com', N'Cardiology', N'Interventional cardiology, cardiac catheterization and stents.'),
  (N'laila@clinic.com', N'Cardiology', N'Focus on arrhythmia and ECG interpretation.'),
  (N'omar@clinic.com',  N'Cardiology', N'Cardiac rehabilitation and follow-up of chronic patients.'),
  (N'heba@clinic.com',  N'Dermatology',N'Recently joined the clinic. Adult skin diseases.')
) AS v(email, specialty, bio)
JOIN users u ON u.email = v.email
JOIN specialties s ON s.name_en = v.specialty
WHERE NOT EXISTS (SELECT 1 FROM doctors d WHERE d.user_id = u.user_id);
GO


INSERT INTO patients (user_id, phone, date_of_birth, gender, consent_at)
SELECT u.user_id, N'+201001234567', '1992-05-14', N'Female', SYSDATETIME()
FROM users u
WHERE u.email = N'patient1@clinic.com'
  AND NOT EXISTS (SELECT 1 FROM patients p WHERE p.user_id = u.user_id);
GO


DECLARE @day INT = 1;
WHILE @day <= 7
BEGIN
    DECLARE @start DATETIME2 = DATEADD(HOUR, 9, CAST(CAST(DATEADD(DAY, @day, SYSDATETIME()) AS DATE) AS DATETIME2));
    DECLARE @i INT = 0;
    WHILE @i < 16
    BEGIN
        INSERT INTO slots (doctor_id, start_time, end_time, status)
        SELECT d.user_id, DATEADD(MINUTE, 30*@i, @start), DATEADD(MINUTE, 30*(@i+1), @start), 'Available'
        FROM doctors d
        WHERE NOT EXISTS (SELECT 1 FROM slots s
                          WHERE s.doctor_id = d.user_id
                            AND s.start_time = DATEADD(MINUTE, 30*@i, @start));
        SET @i += 1;
    END
    SET @day += 1;
END
GO


DECLARE @past_start DATETIME2 = DATEADD(HOUR, 10, CAST(CAST(DATEADD(DAY, -2, SYSDATETIME()) AS DATE) AS DATETIME2));
DECLARE @past_end   DATETIME2 = DATEADD(MINUTE, 30, @past_start);

DECLARE @doc_id INT = (SELECT user_id FROM users WHERE email = N'ahmed@clinic.com');
DECLARE @pat_id INT = (SELECT user_id FROM users WHERE email = N'patient1@clinic.com');

IF NOT EXISTS (SELECT 1 FROM slots WHERE doctor_id = @doc_id AND start_time = @past_start)
BEGIN
    INSERT INTO slots (doctor_id, start_time, end_time, status)
    VALUES (@doc_id, @past_start, @past_end, 'Booked');
END

DECLARE @past_slot_id INT = (SELECT slot_id FROM slots WHERE doctor_id = @doc_id AND start_time = @past_start);

IF NOT EXISTS (SELECT 1 FROM appointments WHERE slot_id = @past_slot_id)
BEGIN
    INSERT INTO appointments (patient_id, slot_id, type, status)
    VALUES (@pat_id, @past_slot_id, 'In-person', 'Completed');
END


DECLARE @past_appt_id INT = (SELECT appointment_id FROM appointments WHERE slot_id = @past_slot_id);

IF @past_appt_id IS NOT NULL
   AND NOT EXISTS (
       SELECT 1
       FROM prescriptions p
       JOIN appointments a ON a.appointment_id = p.appointment_id
       WHERE a.patient_id = @pat_id
   )
BEGIN
    INSERT INTO prescriptions (appointment_id, doctor_id, notes)
    VALUES (@past_appt_id, @doc_id, N'Take after meals. Follow up in 2 weeks.');

    DECLARE @rx_id INT = SCOPE_IDENTITY();
    INSERT INTO prescription_items (prescription_id, drug_name, dosage, frequency, duration)
    VALUES
      (@rx_id, N'Aspirin', N'75mg', N'Once daily', N'30 days'),
      (@rx_id, N'Atorvastatin', N'20mg', N'Once at night', N'30 days');
END
GO