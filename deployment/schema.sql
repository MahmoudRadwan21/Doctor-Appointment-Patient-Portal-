CREATE DATABASE ClinicDB;
GO

USE ClinicDB;
GO

CREATE TABLE users
(
    user_id INT IDENTITY(1,1) PRIMARY KEY,
    full_name NVARCHAR(100) NOT NULL,
    email NVARCHAR(255) NOT NULL UNIQUE,
    password_hash NVARCHAR(255) NOT NULL,
    role NVARCHAR(20) NOT NULL CHECK (role IN ('patient', 'doctor', 'receptionist', 'admin')),
    preferred_language CHAR(2) NOT NULL DEFAULT 'en' CHECK (preferred_language IN ('en', 'ar')),
    failed_attempts INT NOT NULL DEFAULT 0,
    locked_until DATETIME2 NULL,
    must_change_password BIT NOT NULL DEFAULT 0,
    is_active BIT NOT NULL DEFAULT 1
);

CREATE TABLE specialties
(
    specialty_id INT PRIMARY KEY IDENTITY(1,1),
    name_en NVARCHAR(100) NOT NULL UNIQUE,
    name_ar NVARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE patients
(
    user_id INT PRIMARY KEY,
    phone NVARCHAR(20) NULL,
    date_of_birth DATE NOT NULL,
    gender NVARCHAR(10) NOT NULL CHECK (gender IN ('Male', 'Female')),
    consent_at DATETIME2 NOT NULL,

    CONSTRAINT patients_user_FK FOREIGN KEY (user_id)
    REFERENCES users(user_id)
);

CREATE TABLE doctors
(
    user_id INT PRIMARY KEY,
    specialty_id INT NOT NULL,
    bio NVARCHAR(1000) NULL,

    CONSTRAINT doctor_user_FK FOREIGN KEY (user_id)
    REFERENCES users(user_id),

    CONSTRAINT doctor_specialty_FK FOREIGN KEY (specialty_id)
    REFERENCES specialties(specialty_id)
);

CREATE TABLE slots
(
    slot_id INT IDENTITY(1,1) PRIMARY KEY,
    doctor_id INT NOT NULL,
    start_time DATETIME2 NOT NULL,
    end_time DATETIME2 NOT NULL,
    status NVARCHAR(10) NOT NULL DEFAULT 'Available'
        CHECK (status IN ('Available', 'Booked', 'Blocked')),

    CONSTRAINT slots_time_CK CHECK (end_time > start_time),
    CONSTRAINT slots_UNQ UNIQUE (doctor_id, start_time),
    CONSTRAINT slots_doctor_FK FOREIGN KEY (doctor_id)
    REFERENCES doctors(user_id)
);

CREATE TABLE appointments
(
    appointment_id INT IDENTITY(1,1) PRIMARY KEY,
    patient_id INT NOT NULL,
    slot_id INT NOT NULL,
    type NVARCHAR(10) NOT NULL CHECK (type IN ('In-person', 'Online')),
    reason NVARCHAR(500) NULL,
    status NVARCHAR(15) NOT NULL DEFAULT 'Scheduled'
        CHECK (status IN ('Scheduled', 'Completed', 'Cancelled', 'No-Show')),
    reminder_sent BIT NOT NULL DEFAULT 0,
    created_at DATETIME2 NOT NULL DEFAULT SYSDATETIME(),

    CONSTRAINT appointments_patient_FK FOREIGN KEY (patient_id)
    REFERENCES patients(user_id),
    CONSTRAINT appointments_slot_FK FOREIGN KEY (slot_id)
    REFERENCES slots(slot_id)
);
GO

CREATE UNIQUE INDEX one_scheduled_per_slot
ON appointments(slot_id) WHERE status = 'Scheduled';
GO


CREATE TABLE medical_history_versions
(
    version_id INT IDENTITY(1,1) PRIMARY KEY,
    patient_id INT NOT NULL REFERENCES patients(user_id),
    version_no INT NOT NULL,
    diagnoses NVARCHAR(2000) NULL,
    allergies NVARCHAR(2000) NULL,
    chronic_conditions NVARCHAR(2000) NULL,
    notes NVARCHAR(2000) NULL,
    updated_by INT NOT NULL REFERENCES users(user_id),
    updated_at DATETIME2 NOT NULL DEFAULT SYSDATETIME(),
    CONSTRAINT history_version_UNQ UNIQUE (patient_id, version_no)
);

CREATE TABLE prescriptions
(
    prescription_id INT IDENTITY(1,1) PRIMARY KEY,
    appointment_id INT NOT NULL REFERENCES appointments(appointment_id),
    doctor_id INT NOT NULL REFERENCES doctors(user_id),
    issued_at DATETIME2 NOT NULL DEFAULT SYSDATETIME(),
    notes NVARCHAR(1000) NULL
);

CREATE TABLE prescription_items
(
    item_id INT IDENTITY(1,1) PRIMARY KEY,
    prescription_id INT NOT NULL REFERENCES prescriptions(prescription_id),
    drug_name NVARCHAR(100) NOT NULL,
    dosage NVARCHAR(50) NOT NULL,
    frequency NVARCHAR(50) NOT NULL,
    duration NVARCHAR(50) NOT NULL
);

CREATE TABLE follow_ups
(
    follow_up_id INT IDENTITY(1,1) PRIMARY KEY,
    appointment_id INT NOT NULL REFERENCES appointments(appointment_id),
    due_date DATE NOT NULL,
    instructions NVARCHAR(1000) NOT NULL,
    status NVARCHAR(10) NOT NULL DEFAULT 'Pending'
        CHECK (status IN ('Pending', 'Reported', 'Reviewed')),
    reminder_sent BIT NOT NULL DEFAULT 0
);

CREATE TABLE follow_up_reports
(
    report_id INT IDENTITY(1,1) PRIMARY KEY,
    follow_up_id INT NOT NULL UNIQUE REFERENCES follow_ups(follow_up_id),
    symptoms NVARCHAR(2000) NOT NULL,
    submitted_at DATETIME2 NOT NULL DEFAULT SYSDATETIME(),
    doctor_response NVARCHAR(2000) NULL,
    reviewed_at DATETIME2 NULL
);

CREATE TABLE ratings
(
    rating_id INT IDENTITY(1,1) PRIMARY KEY,
    appointment_id INT NOT NULL UNIQUE REFERENCES appointments(appointment_id),
    score INT NOT NULL CHECK (score BETWEEN 1 AND 5),
    comment NVARCHAR(1000) NULL,
    created_at DATETIME2 NOT NULL DEFAULT SYSDATETIME()
);

CREATE TABLE notifications
(
    notification_id INT IDENTITY(1,1) PRIMARY KEY,
    user_id INT NOT NULL REFERENCES users(user_id),
    type NVARCHAR(30) NOT NULL,
    message NVARCHAR(500) NOT NULL,
    is_read BIT NOT NULL DEFAULT 0,
    created_at DATETIME2 NOT NULL DEFAULT SYSDATETIME()
);

CREATE TABLE consultation_requests
(
    request_id INT IDENTITY(1,1) PRIMARY KEY,
    appointment_id INT NOT NULL UNIQUE REFERENCES appointments(appointment_id),
    status NVARCHAR(15) NOT NULL DEFAULT 'Pending'
        CHECK (status IN ('Pending', 'Link Sent')),
    meeting_link NVARCHAR(500) NULL,
    created_at DATETIME2 NOT NULL DEFAULT SYSDATETIME()
);

CREATE TABLE activity_logs
(
    log_id INT IDENTITY(1,1) PRIMARY KEY,
    user_id INT NULL REFERENCES users(user_id),
    action NVARCHAR(50) NOT NULL,
    details NVARCHAR(500) NULL,
    created_at DATETIME2 NOT NULL DEFAULT SYSDATETIME()
);

CREATE TABLE password_reset_tokens
(
    token_id INT IDENTITY(1,1) PRIMARY KEY,
    user_id INT NOT NULL REFERENCES users(user_id),
    token_hash CHAR(64) NOT NULL UNIQUE,
    expires_at DATETIME2 NOT NULL,
    used BIT NOT NULL DEFAULT 0
);
GO

CREATE INDEX doctors_specialty_IX ON doctors(specialty_id);
GO


SELECT name FROM sys.tables ORDER BY name;

CREATE TABLE favorite_doctors (
    patient_id INT NOT NULL REFERENCES patients(patient_id),
    doctor_id INT NOT NULL REFERENCES doctors(doctor_id),
    created_at DATETIME2 NOT NULL DEFAULT SYSDATETIME(),
    PRIMARY KEY (patient_id, doctor_id)
);

ALTER TABLE users ADD profile_picture NVARCHAR(255) NULL;