-- Demo data. Run AFTER schema.sql, once.
-- Passwords:  admin@clinic.com = Admin@123 | doctors + receptionist = Staff@123 | patients = Patient@123
USE ClinicDB;
GO

IF NOT EXISTS (SELECT 1 FROM specialties)
BEGIN
    INSERT INTO specialties (name_en, name_ar) VALUES
        (N'Cardiology',   N'القلب'),
        (N'Dermatology',  N'الجلدية'),
        (N'ENT',          N'الأنف والأذن والحنجرة'),
        (N'Neurology',    N'المخ والأعصاب'),
        (N'Orthopedics',  N'العظام'),
        (N'Pediatrics',   N'الأطفال'),
        (N'Psychiatry',   N'الطب النفسي'),
        (N'Ophthalmology',N'العيون');
END
GO

IF NOT EXISTS (SELECT 1 FROM users)
BEGIN
    INSERT INTO users (full_name, email, password_hash, role) VALUES
        (N'System Admin',     'admin@clinic.com',     'scrypt:32768:8:1$uH9cBohJlne3tluB$6b168f659c6a6fd8dd63a9e1d09f8e148f6a7ab7679c6edd6fcd3e0ca73b13da6eb373a3ab167585f10573f6bc4ebe18dcb93f061560cce1e15f31dba49dee10',   'admin'),
        (N'Reception Desk',   'reception@clinic.com', 'scrypt:32768:8:1$Q6w3P0ZzlBOMqAIY$69a1592675fe2ca78a88ef829410e6c8b3216095267d63704ce3be4a6de84862a0ea0130a366f9289db8a3b247af57d69b7d621c4cac6eb446fd6431b8392a10',   'receptionist'),
        (N'Dr. Ahmed Hassan', 'ahmed@clinic.com',     'scrypt:32768:8:1$Q6w3P0ZzlBOMqAIY$69a1592675fe2ca78a88ef829410e6c8b3216095267d63704ce3be4a6de84862a0ea0130a366f9289db8a3b247af57d69b7d621c4cac6eb446fd6431b8392a10',   'doctor'),
        (N'Dr. Mona Samir',   'mona@clinic.com',      'scrypt:32768:8:1$Q6w3P0ZzlBOMqAIY$69a1592675fe2ca78a88ef829410e6c8b3216095267d63704ce3be4a6de84862a0ea0130a366f9289db8a3b247af57d69b7d621c4cac6eb446fd6431b8392a10',   'doctor'),
        (N'Dr. Laila Nabil',  'laila@clinic.com',     'scrypt:32768:8:1$Q6w3P0ZzlBOMqAIY$69a1592675fe2ca78a88ef829410e6c8b3216095267d63704ce3be4a6de84862a0ea0130a366f9289db8a3b247af57d69b7d621c4cac6eb446fd6431b8392a10',   'doctor'),
        (N'Dr. Omar Fathy',   'omar@clinic.com',      'scrypt:32768:8:1$Q6w3P0ZzlBOMqAIY$69a1592675fe2ca78a88ef829410e6c8b3216095267d63704ce3be4a6de84862a0ea0130a366f9289db8a3b247af57d69b7d621c4cac6eb446fd6431b8392a10',   'doctor'),
        (N'Sara Ali',         'sara@clinic.com',      'scrypt:32768:8:1$IDAap3Iddn0Ki0KA$884333d9ab2bef0974f37fbec773ba31f67f9604cfd705c48022e0637ecf458031490e20e91fe35e6f348162c0c1fb10e114a9b9744e8bf574904e6f2901ec3d', 'patient'),
        (N'Omar Nabil',       'omarn@clinic.com',     'scrypt:32768:8:1$IDAap3Iddn0Ki0KA$884333d9ab2bef0974f37fbec773ba31f67f9604cfd705c48022e0637ecf458031490e20e91fe35e6f348162c0c1fb10e114a9b9744e8bf574904e6f2901ec3d', 'patient');

    INSERT INTO doctors (user_id, specialty_id, bio)
    SELECT u.user_id, s.specialty_id, d.bio
    FROM (VALUES
        ('ahmed@clinic.com', 'Cardiology',  N'Consultant cardiologist, 12 years of experience in heart failure.'),
        ('mona@clinic.com',  'Cardiology',  N'Specialist in echocardiography and preventive cardiology.'),
        ('laila@clinic.com', 'Dermatology', N'Skin diseases, acne and laser treatment.'),
        ('omar@clinic.com',  'Pediatrics',  N'Child health, vaccination and growth follow-up.')
    ) AS d(email, specialty, bio)
    JOIN users u ON u.email = d.email
    JOIN specialties s ON s.name_en = d.specialty;

    INSERT INTO patients (user_id, phone, date_of_birth, gender, consent_at)
    SELECT user_id, '+20 100 000 0001', '1992-03-14', 'Female', SYSDATETIME() FROM users WHERE email = 'sara@clinic.com';
    INSERT INTO patients (user_id, phone, date_of_birth, gender, consent_at)
    SELECT user_id, '+20 100 000 0002', '1985-07-02', 'Male', SYSDATETIME() FROM users WHERE email = 'omarn@clinic.com';
END
GO

-- 30-minute slots, 09:00 to 17:00, for the next 3 days, for every doctor
IF NOT EXISTS (SELECT 1 FROM slots)
BEGIN
    DECLARE @day INT = 1;
    DECLARE @t DATETIME2;
    DECLARE @end DATETIME2;
    WHILE @day <= 3
    BEGIN
        SET @t = DATEADD(HOUR, 9, CAST(CAST(DATEADD(DAY, @day, GETDATE()) AS DATE) AS DATETIME2));
        SET @end = DATEADD(HOUR, 17, CAST(CAST(DATEADD(DAY, @day, GETDATE()) AS DATE) AS DATETIME2));
        WHILE @t < @end
        BEGIN
            INSERT INTO slots (doctor_id, start_time, end_time)
            SELECT user_id, @t, DATEADD(MINUTE, 30, @t) FROM doctors;
            SET @t = DATEADD(MINUTE, 30, @t);
        END
        SET @day = @day + 1;
    END
END
GO

SELECT role, COUNT(*) AS n FROM users GROUP BY role;
SELECT COUNT(*) AS slots_created FROM slots;