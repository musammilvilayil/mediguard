-- The MediGuard tables as plain SQL, for MySQL 8. Written by scripts/write_schema.py.
-- The application creates them with Alembic (backend/alembic), which gives the same result.

CREATE DATABASE IF NOT EXISTS mediguard_db CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE mediguard_db;

CREATE TABLE active_ingredients (
  ingredient_id INTEGER NOT NULL AUTO_INCREMENT,
  name VARCHAR(150) NOT NULL,
  created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (ingredient_id),
  CHECK (name <> ''),
  UNIQUE (name)
) ENGINE=InnoDB;

CREATE TABLE data_sources (
  source_id INTEGER NOT NULL AUTO_INCREMENT,
  code VARCHAR(30) NOT NULL,
  name VARCHAR(150) NOT NULL,
  publisher VARCHAR(150),
  url VARCHAR(500),
  licence VARCHAR(150),
  licence_url VARCHAR(500),
  usage_note VARCHAR(500),
  is_demo BOOL NOT NULL DEFAULT 0,
  imported_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  last_synced_at TIMESTAMP NULL,
  PRIMARY KEY (source_id),
  UNIQUE (code)
) ENGINE=InnoDB;

CREATE TABLE manufacturers (
  manufacturer_id INTEGER NOT NULL AUTO_INCREMENT,
  name VARCHAR(150) NOT NULL,
  country VARCHAR(80),
  address VARCHAR(300),
  created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (manufacturer_id),
  CHECK (name <> ''),
  UNIQUE (name)
) ENGINE=InnoDB;

CREATE TABLE users (
  user_id INTEGER NOT NULL AUTO_INCREMENT,
  full_name VARCHAR(100) NOT NULL,
  email VARCHAR(150) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  `role` ENUM('CONSUMER','HEALTHCARE_PROFESSIONAL','ADMIN') NOT NULL,
  phone VARCHAR(20),
  designation VARCHAR(100),
  organisation VARCHAR(150),
  registration_number VARCHAR(60),
  approval_status ENUM('PENDING','APPROVED','REJECTED') NOT NULL DEFAULT 'APPROVED',
  is_active BOOL NOT NULL DEFAULT 1,
  created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (user_id),
  UNIQUE (email)
) ENGINE=InnoDB;

CREATE TABLE audit_events (
  event_id INTEGER NOT NULL AUTO_INCREMENT,
  actor_user_id INTEGER,
  event_type VARCHAR(50) NOT NULL,
  event_data JSON,
  created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (event_id),
  CHECK (event_type <> ''),
  FOREIGN KEY(actor_user_id) REFERENCES users (user_id)
) ENGINE=InnoDB;

CREATE INDEX ix_audit_events_created_at ON audit_events (created_at);

CREATE INDEX ix_audit_events_type_date ON audit_events (event_type, created_at);

CREATE TABLE data_sync_logs (
  sync_id INTEGER NOT NULL AUTO_INCREMENT,
  source_id INTEGER,
  dataset VARCHAR(50) NOT NULL,
  file_name VARCHAR(255),
  imported_by INTEGER,
  status ENUM('COMPLETED','PARTIAL','FAILED') NOT NULL,
  rows_added INTEGER NOT NULL DEFAULT 0,
  rows_updated INTEGER NOT NULL DEFAULT 0,
  rows_rejected INTEGER NOT NULL DEFAULT 0,
  problems JSON,
  created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (sync_id),
  FOREIGN KEY(source_id) REFERENCES data_sources (source_id),
  FOREIGN KEY(imported_by) REFERENCES users (user_id)
) ENGINE=InnoDB;

CREATE INDEX ix_data_sync_logs_created_at ON data_sync_logs (created_at);

CREATE TABLE medicines (
  medicine_id INTEGER NOT NULL AUTO_INCREMENT,
  medicine_name VARCHAR(150) NOT NULL,
  brand_name VARCHAR(150),
  generic_name VARCHAR(150),
  manufacturer_id INTEGER NOT NULL,
  dosage_form VARCHAR(50),
  strength VARCHAR(50),
  route VARCHAR(50),
  release_type VARCHAR(50),
  therapeutic_category VARCHAR(150),
  formulation_key VARCHAR(400),
  source_id INTEGER,
  source_url VARCHAR(500),
  source_reference VARCHAR(255),
  last_verified DATE,
  created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (medicine_id),
  FOREIGN KEY(manufacturer_id) REFERENCES manufacturers (manufacturer_id) ON DELETE RESTRICT,
  FOREIGN KEY(source_id) REFERENCES data_sources (source_id)
) ENGINE=InnoDB;

CREATE INDEX ix_medicines_brand_name ON medicines (brand_name);

CREATE INDEX ix_medicines_formulation_key ON medicines (formulation_key);

CREATE INDEX ix_medicines_generic_name ON medicines (generic_name);

CREATE INDEX ix_medicines_medicine_name ON medicines (medicine_name);

CREATE TABLE notifications (
  notification_id INTEGER NOT NULL AUTO_INCREMENT,
  user_id INTEGER NOT NULL,
  kind VARCHAR(50) NOT NULL,
  title VARCHAR(150) NOT NULL,
  message VARCHAR(500) NOT NULL,
  link VARCHAR(255),
  is_read BOOL NOT NULL DEFAULT 0,
  created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  read_at TIMESTAMP NULL,
  PRIMARY KEY (notification_id),
  FOREIGN KEY(user_id) REFERENCES users (user_id)
) ENGINE=InnoDB;

CREATE INDEX ix_notifications_user_read ON notifications (user_id, is_read, created_at);

CREATE TABLE medicine_availability_records (
  availability_id INTEGER NOT NULL AUTO_INCREMENT,
  medicine_id INTEGER NOT NULL,
  country_code VARCHAR(2) NOT NULL,
  supply_status ENUM('SUPPLY_CONFIRMED','SUPPLY_NOT_CONFIRMED','STATUS_UNKNOWN') NOT NULL DEFAULT 'STATUS_UNKNOWN',
  distributor VARCHAR(255),
  distribution_notes VARCHAR(500),
  procurement VARCHAR(500),
  patient_support_url VARCHAR(500),
  source_id INTEGER NOT NULL,
  source_url VARCHAR(500),
  last_verified DATE,
  updated_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (availability_id),
  UNIQUE (medicine_id, country_code),
  FOREIGN KEY(medicine_id) REFERENCES medicines (medicine_id) ON DELETE CASCADE,
  FOREIGN KEY(source_id) REFERENCES data_sources (source_id)
) ENGINE=InnoDB;

CREATE TABLE medicine_batches (
  batch_id INTEGER NOT NULL AUTO_INCREMENT,
  medicine_id INTEGER NOT NULL,
  batch_number VARCHAR(100) NOT NULL,
  manufacturing_date DATE,
  expiry_date DATE,
  reference_code VARCHAR(150),
  created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (batch_id),
  UNIQUE (medicine_id, batch_number),
  CHECK (manufacturing_date IS NULL OR expiry_date IS NULL OR expiry_date >= manufacturing_date),
  FOREIGN KEY(medicine_id) REFERENCES medicines (medicine_id)
) ENGINE=InnoDB;

CREATE INDEX ix_medicine_batches_batch_number ON medicine_batches (batch_number);

CREATE TABLE medicine_clinical_trials (
  trial_id INTEGER NOT NULL AUTO_INCREMENT,
  medicine_id INTEGER NOT NULL,
  trial_number VARCHAR(50) NOT NULL,
  title VARCHAR(500) NOT NULL,
  trial_status ENUM('RECRUITING','NOT_YET_RECRUITING','ACTIVE_NOT_RECRUITING','ENROLLING_BY_INVITATION','ENDED') NOT NULL,
  phase VARCHAR(50),
  conditions VARCHAR(500),
  sponsor VARCHAR(255),
  countries VARCHAR(1000),
  registry_updated DATE,
  source_id INTEGER NOT NULL,
  source_url VARCHAR(500),
  last_verified DATE,
  updated_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (trial_id),
  UNIQUE (medicine_id, trial_number),
  FOREIGN KEY(medicine_id) REFERENCES medicines (medicine_id) ON DELETE CASCADE,
  FOREIGN KEY(source_id) REFERENCES data_sources (source_id)
) ENGINE=InnoDB;

CREATE TABLE medicine_country_status (
  status_id INTEGER NOT NULL AUTO_INCREMENT,
  medicine_id INTEGER NOT NULL,
  country_code VARCHAR(2) NOT NULL,
  country_name VARCHAR(80) NOT NULL,
  product_name VARCHAR(255),
  manufacturer VARCHAR(150),
  authorisation_holder VARCHAR(150),
  regulator VARCHAR(150),
  approval_status ENUM('APPROVED_IN_COUNTRY','INVESTIGATIONAL','NOT_APPROVED_IN_SOURCE','STATUS_UNKNOWN') NOT NULL DEFAULT 'STATUS_UNKNOWN',
  approval_date DATE,
  authorisation_number VARCHAR(100),
  approved_indication TEXT,
  orphan_status ENUM('ORPHAN_DESIGNATED','STATUS_UNKNOWN') NOT NULL DEFAULT 'STATUS_UNKNOWN',
  orphan_date DATE,
  orphan_designation TEXT,
  orphan_url VARCHAR(500),
  marketing_status ENUM('MARKETED','DISCONTINUED','STATUS_UNKNOWN') NOT NULL DEFAULT 'STATUS_UNKNOWN',
  official_url VARCHAR(500),
  remarks VARCHAR(500),
  source_id INTEGER NOT NULL,
  last_verified DATE,
  updated_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (status_id),
  UNIQUE (medicine_id, country_code),
  FOREIGN KEY(medicine_id) REFERENCES medicines (medicine_id) ON DELETE CASCADE,
  FOREIGN KEY(source_id) REFERENCES data_sources (source_id)
) ENGINE=InnoDB;

CREATE INDEX ix_medicine_country_status_country ON medicine_country_status (country_code, approval_status);

CREATE TABLE medicine_information (
  information_id INTEGER NOT NULL AUTO_INCREMENT,
  medicine_id INTEGER,
  ingredient_id INTEGER,
  basis ENUM('APPROVED_LABEL','EDUCATIONAL') NOT NULL,
  jurisdiction VARCHAR(80),
  classification VARCHAR(100),
  uses TEXT,
  mechanism TEXT,
  side_effects TEXT,
  precautions TEXT,
  contraindications TEXT,
  storage TEXT,
  source_id INTEGER NOT NULL,
  source_url VARCHAR(500),
  source_reference VARCHAR(255),
  source_updated DATE,
  last_verified DATE,
  updated_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (information_id),
  CHECK ((medicine_id IS NULL) <> (ingredient_id IS NULL)),
  FOREIGN KEY(medicine_id) REFERENCES medicines (medicine_id) ON DELETE CASCADE,
  FOREIGN KEY(ingredient_id) REFERENCES active_ingredients (ingredient_id) ON DELETE CASCADE,
  FOREIGN KEY(source_id) REFERENCES data_sources (source_id)
) ENGINE=InnoDB;

CREATE INDEX ix_medicine_information_ingredient ON medicine_information (ingredient_id);

CREATE INDEX ix_medicine_information_medicine ON medicine_information (medicine_id);

CREATE TABLE medicine_ingredients (
  medicine_id INTEGER NOT NULL,
  ingredient_id INTEGER NOT NULL,
  strength VARCHAR(50),
  position INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (medicine_id, ingredient_id),
  FOREIGN KEY(medicine_id) REFERENCES medicines (medicine_id) ON DELETE CASCADE,
  FOREIGN KEY(ingredient_id) REFERENCES active_ingredients (ingredient_id)
) ENGINE=InnoDB;

CREATE INDEX ix_medicine_ingredients_ingredient ON medicine_ingredients (ingredient_id);

CREATE TABLE medicine_price_records (
  price_id INTEGER NOT NULL AUTO_INCREMENT,
  price_type ENUM('MRP','CEILING_PRICE') NOT NULL,
  medicine_id INTEGER,
  formulation_key VARCHAR(400),
  amount NUMERIC(10, 2) NOT NULL,
  currency VARCHAR(3) NOT NULL DEFAULT 'INR',
  pack_size VARCHAR(50),
  units_per_pack NUMERIC(8, 2),
  unit_name VARCHAR(30),
  source_id INTEGER NOT NULL,
  source_url VARCHAR(500),
  source_reference VARCHAR(255),
  effective_date DATE,
  valid_until DATE,
  last_verified DATE,
  is_current BOOL NOT NULL DEFAULT 1,
  created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (price_id),
  CHECK (amount > 0),
  CHECK (units_per_pack IS NULL OR units_per_pack > 0),
  CHECK ((price_type = 'MRP' AND medicine_id IS NOT NULL) OR (price_type = 'CEILING_PRICE' AND formulation_key IS NOT NULL)),
  FOREIGN KEY(medicine_id) REFERENCES medicines (medicine_id) ON DELETE CASCADE,
  FOREIGN KEY(source_id) REFERENCES data_sources (source_id)
) ENGINE=InnoDB;

CREATE INDEX ix_medicine_price_records_formulation ON medicine_price_records (formulation_key, price_type);

CREATE INDEX ix_medicine_price_records_medicine ON medicine_price_records (medicine_id, is_current);

CREATE TABLE rare_disease_medicines (
  rare_id INTEGER NOT NULL AUTO_INCREMENT,
  medicine_id INTEGER NOT NULL,
  associated_diseases TEXT NOT NULL,
  other_brands VARCHAR(255),
  atc_code VARCHAR(20),
  official_site VARCHAR(500),
  is_listed BOOL NOT NULL DEFAULT 1,
  source_id INTEGER NOT NULL,
  source_url VARCHAR(500),
  last_verified DATE,
  created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (rare_id),
  UNIQUE (medicine_id),
  FOREIGN KEY(medicine_id) REFERENCES medicines (medicine_id) ON DELETE CASCADE,
  FOREIGN KEY(source_id) REFERENCES data_sources (source_id)
) ENGINE=InnoDB;

CREATE TABLE medicine_interactions (
  interaction_id INTEGER NOT NULL AUTO_INCREMENT,
  information_id INTEGER NOT NULL,
  interacts_with VARCHAR(150),
  description TEXT NOT NULL,
  PRIMARY KEY (interaction_id),
  FOREIGN KEY(information_id) REFERENCES medicine_information (information_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE INDEX ix_medicine_interactions_information ON medicine_interactions (information_id);

CREATE TABLE medicine_qr_codes (
  qr_id INTEGER NOT NULL AUTO_INCREMENT,
  medicine_id INTEGER NOT NULL,
  batch_id INTEGER,
  gtin VARCHAR(14),
  serial_number VARCHAR(50),
  code_text VARCHAR(500),
  code_key VARCHAR(255) NOT NULL,
  is_active BOOL NOT NULL DEFAULT 1,
  note VARCHAR(255),
  created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (qr_id),
  CHECK (gtin IS NOT NULL OR code_text IS NOT NULL),
  FOREIGN KEY(medicine_id) REFERENCES medicines (medicine_id) ON DELETE CASCADE,
  FOREIGN KEY(batch_id) REFERENCES medicine_batches (batch_id) ON DELETE CASCADE,
  UNIQUE (code_key)
) ENGINE=InnoDB;

CREATE INDEX ix_medicine_qr_codes_gtin ON medicine_qr_codes (gtin);

CREATE TABLE verifications (
  verification_id INTEGER NOT NULL AUTO_INCREMENT,
  user_id INTEGER,
  actor_role ENUM('CONSUMER','HEALTHCARE_PROFESSIONAL','ADMIN') NOT NULL,
  batch_id INTEGER,
  medicine_id INTEGER,
  image_path VARCHAR(255) NOT NULL,
  verification_status ENUM('APPEARS_GENUINE','SUSPICIOUS','UNABLE_TO_VERIFY') NOT NULL,
  verification_date TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (verification_id),
  CHECK (user_id IS NOT NULL OR actor_role = 'CONSUMER'),
  FOREIGN KEY(user_id) REFERENCES users (user_id),
  FOREIGN KEY(batch_id) REFERENCES medicine_batches (batch_id),
  FOREIGN KEY(medicine_id) REFERENCES medicines (medicine_id)
) ENGINE=InnoDB;

CREATE INDEX ix_verifications_status_date ON verifications (verification_status, verification_date);

CREATE INDEX ix_verifications_user_date ON verifications (user_id, verification_date);

CREATE TABLE expert_review_requests (
  request_id INTEGER NOT NULL AUTO_INCREMENT,
  review_number VARCHAR(20),
  verification_id INTEGER NOT NULL,
  consumer_id INTEGER NOT NULL,
  professional_id INTEGER,
  status ENUM('PENDING','ASSIGNED','IN_REVIEW','RESPONSE_SENT','CLOSED') NOT NULL DEFAULT 'PENDING',
  ai_report JSON NOT NULL,
  consumer_message VARCHAR(1000),
  submitted_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  assigned_at TIMESTAMP NULL,
  started_at TIMESTAMP NULL,
  responded_at TIMESTAMP NULL,
  closed_at TIMESTAMP NULL,
  PRIMARY KEY (request_id),
  UNIQUE (review_number),
  UNIQUE (verification_id),
  FOREIGN KEY(verification_id) REFERENCES verifications (verification_id),
  FOREIGN KEY(consumer_id) REFERENCES users (user_id),
  FOREIGN KEY(professional_id) REFERENCES users (user_id)
) ENGINE=InnoDB;

CREATE INDEX ix_expert_review_requests_consumer ON expert_review_requests (consumer_id, submitted_at);

CREATE INDEX ix_expert_review_requests_professional ON expert_review_requests (professional_id, status);

CREATE INDEX ix_expert_review_requests_status ON expert_review_requests (status, submitted_at);

CREATE TABLE flagged_reports (
  report_id INTEGER NOT NULL AUTO_INCREMENT,
  verification_id INTEGER NOT NULL,
  reported_by INTEGER,
  reporter_role ENUM('CONSUMER','HEALTHCARE_PROFESSIONAL','ADMIN') NOT NULL,
  reviewed_by INTEGER,
  report_reason TEXT NOT NULL,
  review_status ENUM('PENDING','UNDER_REVIEW','RESOLVED','DISMISSED') NOT NULL DEFAULT 'PENDING',
  admin_remarks TEXT,
  reported_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  reviewed_at TIMESTAMP NULL,
  PRIMARY KEY (report_id),
  CHECK (reported_by IS NOT NULL OR reporter_role = 'CONSUMER'),
  FOREIGN KEY(verification_id) REFERENCES verifications (verification_id),
  FOREIGN KEY(reported_by) REFERENCES users (user_id),
  FOREIGN KEY(reviewed_by) REFERENCES users (user_id)
) ENGINE=InnoDB;

CREATE INDEX ix_flagged_reports_status_date ON flagged_reports (review_status, reported_at);

CREATE TABLE price_comparison_history (
  comparison_id INTEGER NOT NULL AUTO_INCREMENT,
  verification_id INTEGER NOT NULL,
  user_id INTEGER,
  medicine_id INTEGER,
  products_shown INTEGER NOT NULL,
  lowest_unit_price NUMERIC(12, 4),
  highest_unit_price NUMERIC(12, 4),
  compared_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (comparison_id),
  FOREIGN KEY(verification_id) REFERENCES verifications (verification_id),
  FOREIGN KEY(user_id) REFERENCES users (user_id),
  FOREIGN KEY(medicine_id) REFERENCES medicines (medicine_id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE INDEX ix_price_comparison_history_date ON price_comparison_history (compared_at);

CREATE TABLE qr_scan_history (
  scan_id INTEGER NOT NULL AUTO_INCREMENT,
  user_id INTEGER,
  qr_id INTEGER,
  medicine_id INTEGER,
  content VARCHAR(500),
  content_format VARCHAR(30) NOT NULL,
  gtin VARCHAR(14),
  batch_number VARCHAR(100),
  serial_number VARCHAR(50),
  expiry_date DATE,
  scan_status ENUM('VERIFIED_INFORMATION','UNREGISTERED_CODE','INFORMATION_MISMATCH','UNABLE_TO_VERIFY') NOT NULL,
  reasons JSON,
  review_status ENUM('NOT_NEEDED','PENDING','UNDER_REVIEW','RESOLVED','DISMISSED') NOT NULL DEFAULT 'NOT_NEEDED',
  discrepancy_note TEXT,
  reported_by INTEGER,
  admin_remarks TEXT,
  reviewed_by INTEGER,
  reviewed_at TIMESTAMP NULL,
  scanned_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (scan_id),
  FOREIGN KEY(user_id) REFERENCES users (user_id),
  FOREIGN KEY(qr_id) REFERENCES medicine_qr_codes (qr_id) ON DELETE SET NULL,
  FOREIGN KEY(medicine_id) REFERENCES medicines (medicine_id) ON DELETE SET NULL,
  FOREIGN KEY(reported_by) REFERENCES users (user_id),
  FOREIGN KEY(reviewed_by) REFERENCES users (user_id)
) ENGINE=InnoDB;

CREATE INDEX ix_qr_scan_history_review ON qr_scan_history (review_status, scanned_at);

CREATE INDEX ix_qr_scan_history_status_date ON qr_scan_history (scan_status, scanned_at);

CREATE INDEX ix_qr_scan_history_user ON qr_scan_history (user_id, scanned_at);

CREATE TABLE verification_details (
  detail_id INTEGER NOT NULL AUTO_INCREMENT,
  verification_id INTEGER NOT NULL,
  ocr_medicine_name VARCHAR(150),
  ocr_batch_number VARCHAR(100),
  ocr_manufacturing_date DATE,
  ocr_expiry_date DATE,
  ocr_composition VARCHAR(150),
  ocr_manufacturer VARCHAR(150),
  qr_payload VARCHAR(250),
  fields_edited_by_user JSON,
  quality_score INTEGER,
  confidence INTEGER,
  yolo_detected BOOL NOT NULL,
  cnn_score NUMERIC(5, 4),
  database_match BOOL,
  ai_analysis TEXT,
  professional_notes TEXT,
  notes_by INTEGER,
  notes_at TIMESTAMP NULL,
  PRIMARY KEY (detail_id),
  CHECK (quality_score IS NULL OR quality_score BETWEEN 0 AND 100),
  CHECK (confidence IS NULL OR confidence BETWEEN 0 AND 100),
  UNIQUE (verification_id),
  FOREIGN KEY(verification_id) REFERENCES verifications (verification_id),
  FOREIGN KEY(notes_by) REFERENCES users (user_id)
) ENGINE=InnoDB;

CREATE TABLE expert_review_activity (
  activity_id INTEGER NOT NULL AUTO_INCREMENT,
  request_id INTEGER NOT NULL,
  actor_id INTEGER,
  action VARCHAR(50) NOT NULL,
  from_status VARCHAR(20),
  to_status VARCHAR(20),
  note VARCHAR(500),
  created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (activity_id),
  FOREIGN KEY(request_id) REFERENCES expert_review_requests (request_id),
  FOREIGN KEY(actor_id) REFERENCES users (user_id)
) ENGINE=InnoDB;

CREATE INDEX ix_expert_review_activity_request ON expert_review_activity (request_id, created_at);

CREATE TABLE expert_review_responses (
  response_id INTEGER NOT NULL AUTO_INCREMENT,
  request_id INTEGER NOT NULL,
  professional_id INTEGER NOT NULL,
  professional_name VARCHAR(100) NOT NULL,
  professional_designation VARCHAR(100),
  package_observations TEXT,
  identified_discrepancies TEXT,
  professional_assessment TEXT,
  recommendations TEXT,
  additional_remarks TEXT,
  sent_at TIMESTAMP NULL,
  created_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (response_id),
  UNIQUE (request_id),
  FOREIGN KEY(request_id) REFERENCES expert_review_requests (request_id),
  FOREIGN KEY(professional_id) REFERENCES users (user_id)
) ENGINE=InnoDB;

CREATE TABLE verification_findings (
  finding_id INTEGER NOT NULL AUTO_INCREMENT,
  detail_id INTEGER NOT NULL,
  kind VARCHAR(10) NOT NULL,
  description VARCHAR(500) NOT NULL,
  PRIMARY KEY (finding_id),
  CHECK (kind IN ('ISSUE','EVIDENCE')),
  FOREIGN KEY(detail_id) REFERENCES verification_details (detail_id) ON DELETE CASCADE
) ENGINE=InnoDB;
