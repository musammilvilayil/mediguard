-- MediGuard schema for MySQL 8 (InnoDB): exactly six tables.
-- `docker compose up` creates the same tables through Alembic (backend/alembic).
-- Use this file to create them by hand. tests/test_mysql_schema.py checks the two match.

CREATE DATABASE IF NOT EXISTS mediguard_db CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE mediguard_db;

CREATE TABLE users (
  user_id INT AUTO_INCREMENT PRIMARY KEY,
  full_name VARCHAR(100) NOT NULL,
  email VARCHAR(150) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  role ENUM('CONSUMER','PHARMACIST','HEALTHCARE_PROFESSIONAL','ADMIN') NOT NULL,
  phone VARCHAR(20),
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE medicines (
  medicine_id INT AUTO_INCREMENT PRIMARY KEY,
  medicine_name VARCHAR(150) NOT NULL,
  generic_name VARCHAR(150),
  manufacturer VARCHAR(150) NOT NULL,
  dosage_form VARCHAR(50),
  strength VARCHAR(50),
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX ix_medicines_medicine_name (medicine_name)
) ENGINE=InnoDB;

CREATE TABLE medicine_batches (
  batch_id INT AUTO_INCREMENT PRIMARY KEY,
  medicine_id INT NOT NULL,
  batch_number VARCHAR(100) NOT NULL,
  manufacturing_date DATE,
  expiry_date DATE,
  reference_code VARCHAR(150),
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  UNIQUE (medicine_id, batch_number),
  INDEX ix_medicine_batches_batch_number (batch_number),
  FOREIGN KEY (medicine_id) REFERENCES medicines(medicine_id),
  CHECK (manufacturing_date IS NULL OR expiry_date IS NULL OR expiry_date >= manufacturing_date)
) ENGINE=InnoDB;

CREATE TABLE verifications (
  verification_id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  batch_id INT NULL,
  image_path VARCHAR(255) NOT NULL,
  verification_status ENUM('APPEARS_GENUINE','SUSPICIOUS','UNABLE_TO_VERIFY') NOT NULL,
  verification_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  INDEX ix_verifications_user_date (user_id, verification_date),
  INDEX ix_verifications_status_date (verification_status, verification_date),
  FOREIGN KEY (user_id) REFERENCES users(user_id),
  FOREIGN KEY (batch_id) REFERENCES medicine_batches(batch_id)
) ENGINE=InnoDB;

CREATE TABLE verification_details (
  detail_id INT AUTO_INCREMENT PRIMARY KEY,
  verification_id INT NOT NULL UNIQUE,
  ocr_medicine_name VARCHAR(150),
  ocr_batch_number VARCHAR(100),
  ocr_manufacturing_date DATE,
  ocr_expiry_date DATE,
  yolo_detected BOOLEAN NOT NULL,
  cnn_score DECIMAL(5,4),
  database_match BOOLEAN,
  ai_analysis TEXT,
  FOREIGN KEY (verification_id) REFERENCES verifications(verification_id)
) ENGINE=InnoDB;

CREATE TABLE flagged_reports (
  report_id INT AUTO_INCREMENT PRIMARY KEY,
  verification_id INT NOT NULL,
  reported_by INT NOT NULL,
  reviewed_by INT NULL,
  report_reason TEXT NOT NULL,
  review_status ENUM('PENDING','UNDER_REVIEW','RESOLVED','DISMISSED') NOT NULL DEFAULT 'PENDING',
  admin_remarks TEXT,
  reported_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  reviewed_at TIMESTAMP NULL,
  INDEX ix_flagged_reports_status_date (review_status, reported_at),
  FOREIGN KEY (verification_id) REFERENCES verifications(verification_id),
  FOREIGN KEY (reported_by) REFERENCES users(user_id),
  FOREIGN KEY (reviewed_by) REFERENCES users(user_id)
) ENGINE=InnoDB;
