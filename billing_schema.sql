-- Run AFTER deployment/schema.sql on SQL Server.
USE ClinicDB;
GO
IF OBJECT_ID('dbo.invoices', 'U') IS NULL
BEGIN
 CREATE TABLE dbo.invoices (
  invoice_id INT IDENTITY(1,1) PRIMARY KEY,
  appointment_id INT NOT NULL UNIQUE,
  patient_id INT NOT NULL,
  created_by INT NOT NULL,
  issued_at DATETIME2 NOT NULL DEFAULT SYSDATETIME(),
  status NVARCHAR(10) NOT NULL DEFAULT 'Unpaid' CHECK (status IN ('Paid','Unpaid')),
  total_amount DECIMAL(12,2) NOT NULL DEFAULT 0 CHECK (total_amount >= 0),
  CONSTRAINT invoices_appointment_FK FOREIGN KEY (appointment_id) REFERENCES dbo.appointments(appointment_id),
  CONSTRAINT invoices_patient_FK FOREIGN KEY (patient_id) REFERENCES dbo.patients(user_id),
  CONSTRAINT invoices_creator_FK FOREIGN KEY (created_by) REFERENCES dbo.users(user_id)
 );
END;
GO
IF OBJECT_ID('dbo.invoice_items', 'U') IS NULL
BEGIN
 CREATE TABLE dbo.invoice_items (
  item_id INT IDENTITY(1,1) PRIMARY KEY,
  invoice_id INT NOT NULL,
  description NVARCHAR(255) NOT NULL,
  quantity INT NOT NULL CHECK (quantity > 0),
  unit_price DECIMAL(12,2) NOT NULL CHECK (unit_price >= 0),
  line_total DECIMAL(14,2) NOT NULL CHECK (line_total >= 0),
  CONSTRAINT invoice_items_invoice_FK FOREIGN KEY (invoice_id) REFERENCES dbo.invoices(invoice_id) ON DELETE CASCADE
 );
END;
GO
