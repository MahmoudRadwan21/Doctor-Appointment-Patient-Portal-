-- Demo data. Safe to run more than once: every row is added only if it is not there yet.
-- Run AFTER schema.sql.
-- Passwords:  admin@clinic.com = Admin@123 | doctors + receptionist = Staff@123 | patients = Patient@123
USE ClinicDB;
GO

INSERT INTO specialties (name_en, name_ar)
SELECT v.en, v.ar
FROM (VALUES
    (N'Cardiology',    N'القلب'),
    (N'Dermatology',   N'الجلدية'),
    (N'ENT',           N'الأنف والأذن والحنجرة'),
    (N'Neurology',     N'المخ والأعصاب'),
    (N'Orthopedics',   N'العظام'),
    (N'Pediatrics',    N'الأطفال'),
    (N'Psychiatry',    N'الطب النفسي'),
    (N'Ophthalmology', N'العيون')
) AS v(en, ar)
WHERE NOT EXISTS (SELECT 1 FROM specialties s WHERE s.name_en = v.en OR s.name_ar = v.ar);
GO

INSERT INTO users (full_name, email, password_hash, role)
SELECT v.full_name, v.email, v.pw, v.role
FROM (VALUES
    (N'System Admin',     N'admin@clinic.com',     N'scrypt:32768:8:1$yWeeQZVJE3rLOKc0$0ae51b481304a2066fea182b4333b480cadcb4ce8cbd5648ccbaa8eb79a36c925d5180e7e3cb4bda49da787f5b142d6c331623fe6ae1eb11d05014226009fdb0',   N'admin'),
    (N'Reception Desk',   N'reception@clinic.com', N'scrypt:32768:8:1$nT9gWtdBfrkxOjC1$ef9d0c6ed9b81e8e1a18515a1fa1c14c3ef8981f4ab34af6d053b0438404534e931af1f4b9e39f4f74d19e8e41e236e64132d5b49c7fcdc5dbf8871620061df1',   N'receptionist'),
    (N'Dr. Ahmed Hassan', N'ahmed@clinic.com',     N'scrypt:32768:8:1$nT9gWtdBfrkxOjC1$ef9d0c6ed9b81e8e1a18515a1fa1c14c3ef8981f4ab34af6d053b0438404534e931af1f4b9e39f4f74d19e8e41e236e64132d5b49c7fcdc5dbf8871620061df1',   N'doctor'),
    (N'Dr. Mona Samir',   N'mona@clinic.com',      N'scrypt:32768:8:1$nT9gWtdBfrkxOjC1$ef9d0c6ed9b81e8e1a18515a1fa1c14c3ef8981f4ab34af6d053b0438404534e931af1f4b9e39f4f74d19e8e41e236e64132d5b49c7fcdc5dbf8871620061df1',   N'doctor'),
    (N'Dr. Laila Nabil',  N'laila@clinic.com',     N'scrypt:32768:8:1$nT9gWtdBfrkxOjC1$ef9d0c6ed9b81e8e1a18515a1fa1c14c3ef8981f4ab34af6d053b0438404534e931af1f4b9e39f4f74d19e8e41e236e64132d5b49c7fcdc5dbf8871620061df1',   N'doctor'),
    (N'Dr. Omar Fathy',   N'omar@clinic.com',      N'scrypt:32768:8:1$nT9gWtdBfrkxOjC1$ef9d0c6ed9b81e8e1a18515a1fa1c14c3ef8981f4ab34af6d053b0438404534e931af1f4b9e39f4f74d19e8e41e236e64132d5b49c7fcdc5dbf8871620061df1',   N'doctor'),
    (N'Sara Ali',         N'sara@clinic.com',      N'scrypt:32768:8:1$lY9GltWA9wS6l7Js$507b4894ed237e7725b625c2bbda316ab0cddb121c31ab7d8c905dcd3c0d118e9fcc1f6e9cc15257abc03e986cd6db85689701c86c477615363dc0520422476a', N'patient'),
    (N'Omar Nabil',       N'omarn@clinic.com',     N'scrypt:32768:8:1$lY9GltWA9wS6l7Js$507b4894ed237e7725b625c2bbda316ab0cddb121c31ab7d8c905dcd3c0d118e9fcc1f6e9cc15257abc03e986cd6db85689701c86c477615363dc0520422476a', N'patient')
) AS v(full_name, email, pw, role)
WHERE NOT EXISTS (SELECT 1 FROM users u WHERE u.email = v.email);
GO

INSERT INTO doctors (user_id, specialty_id, bio)
SELECT u.user_id, s.specialty_id, d.bio
FROM (VALUES
    (N'ahmed@clinic.com', N'Cardiology',  N'Consultant cardiologist, 12 years of experience in heart failure.'),
    (N'mona@clinic.com',  N'Cardiology',  N'Specialist in echocardiography and preventive cardiology.'),
    (N'laila@clinic.com', N'Dermatology', N'Skin diseases, acne and laser treatment.'),
    (N'omar@clinic.com',  N'Pediatrics',  N'Child health, vaccination and growth follow-up.')
) AS d(email, specialty, bio)
JOIN users u ON u.email = d.email
JOIN specialties s ON s.name_en = d.specialty
WHERE NOT EXISTS (SELECT 1 FROM doctors x WHERE x.user_id = u.user_id);
GO

INSERT INTO patients (user_id, phone, date_of_birth, gender, consent_at)
SELECT u.user_id, p.phone, p.dob, p.gender, SYSDATETIME()
FROM (VALUES
    (N'sara@clinic.com',  N'+20 100 000 0001', CAST('1992-03-14' AS DATE), N'Female'),
    (N'omarn@clinic.com', N'+20 100 000 0002', CAST('1985-07-02' AS DATE), N'Male')
) AS p(email, phone, dob, gender)
JOIN users u ON u.email = p.email
WHERE NOT EXISTS (SELECT 1 FROM patients x WHERE x.user_id = u.user_id);
GO

-- 30-minute slots, 09:00 to 17:00, for the next 3 days, for every doctor (skips slots that already exist)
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
        SELECT d.user_id, @t, DATEADD(MINUTE, 30, @t)
        FROM doctors d
        WHERE NOT EXISTS (SELECT 1 FROM slots s WHERE s.doctor_id = d.user_id AND s.start_time = @t);
        SET @t = DATEADD(MINUTE, 30, @t);
    END
    SET @day = @day + 1;
END
GO

SELECT role, COUNT(*) AS n FROM users GROUP BY role;
SELECT COUNT(*) AS slots_total FROM slots;
SELECT u.email, u.role FROM users u ORDER BY u.user_id;