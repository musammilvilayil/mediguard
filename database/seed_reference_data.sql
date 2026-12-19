-- SAMPLE DATA FOR DEMONSTRATION ONLY.
-- Every brand, manufacturer, batch number and date below is invented. Nothing here
-- describes a real product, and it must never be used to judge a real medicine.
-- Real data: replace these rows through the admin screens or with your own SQL.
--
-- Loaded by `python -m app.database.seed`, and only into an empty medicines table.

INSERT INTO medicines (medicine_id, medicine_name, generic_name, manufacturer, dosage_form, strength) VALUES
  (1,  'Samplomol 500',     'Paracetamol',               'SAMPLE Northfield Labs', 'Tablet',    '500 mg'),
  (2,  'Samplomol 650',     'Paracetamol',               'SAMPLE Northfield Labs', 'Tablet',    '650 mg'),
  (3,  'Demoxil 250',       'Amoxicillin',               'SAMPLE Northfield Labs', 'Capsule',   '250 mg'),
  (4,  'Demoxil 500',       'Amoxicillin',               'SAMPLE Northfield Labs', 'Capsule',   '500 mg'),
  (5,  'Testifen 400',      'Ibuprofen',                 'SAMPLE Riverbend Pharma', 'Tablet',   '400 mg'),
  (6,  'Mockazole 20',      'Omeprazole',                'SAMPLE Riverbend Pharma', 'Capsule',  '20 mg'),
  (7,  'Trialformin 500',   'Metformin hydrochloride',   'SAMPLE Riverbend Pharma', 'Tablet',   '500 mg'),
  (8,  'Placetrizine 10',   'Cetirizine hydrochloride',  'SAMPLE Riverbend Pharma', 'Tablet',   '10 mg'),
  (9,  'Protodipine 5',     'Amlodipine',                'SAMPLE Harbour Biotech', 'Tablet',    '5 mg'),
  (10, 'Examplostatin 10',  'Atorvastatin',              'SAMPLE Harbour Biotech', 'Tablet',    '10 mg'),
  (11, 'Fictomycin 500',    'Azithromycin',              'SAMPLE Harbour Biotech', 'Tablet',    '500 mg'),
  (12, 'Dummysartan 50',    'Losartan potassium',        'SAMPLE Harbour Biotech', 'Tablet',    '50 mg'),
  (13, 'Specimol Syrup',    'Paracetamol',               'SAMPLE Greenway Care',   'Syrup',     '120 mg/5 ml'),
  (14, 'Prototussin Syrup', 'Dextromethorphan',          'SAMPLE Greenway Care',   'Syrup',     '15 mg/5 ml'),
  (15, 'Samplosone Cream',  'Hydrocortisone',            'SAMPLE Greenway Care',   'Cream',     '1 percent'),
  (16, 'Demohaler 100',     'Salbutamol',                'SAMPLE Greenway Care',   'Inhaler',   '100 mcg');

-- Includes in-date, expired and incomplete records, so every outcome can be shown.
INSERT INTO medicine_batches (medicine_id, batch_number, manufacturing_date, expiry_date, reference_code) VALUES
  (1,  'SMP2401A', '2025-03-01', '2028-02-29', 'SAMPLE-REF-0001'),
  (1,  'SMP2402B', '2025-09-01', '2028-08-31', 'SAMPLE-REF-0002'),
  (1,  'SMP2403C', '2026-04-01', '2029-03-31', 'SAMPLE-REF-0003'),
  (1,  'SMP2100X', '2021-02-01', '2024-01-31', 'SAMPLE-REF-0004'),
  (2,  'SML6501',  '2025-05-01', '2028-04-30', 'SAMPLE-REF-0005'),
  (2,  'SML6502',  '2026-01-01', '2028-12-31', 'SAMPLE-REF-0006'),
  (2,  'SML6503',  '2026-06-01', '2029-05-31', 'SAMPLE-REF-0007'),
  (3,  'DMX2511',  '2025-07-01', '2027-06-30', 'SAMPLE-REF-0008'),
  (3,  'DMX2512',  '2026-02-01', '2028-01-31', 'SAMPLE-REF-0009'),
  (4,  'DMX5021',  '2025-08-01', '2027-07-31', 'SAMPLE-REF-0010'),
  (4,  'DMX5022',  '2026-03-01', '2028-02-29', 'SAMPLE-REF-0011'),
  (4,  'DMX5008',  '2022-05-01', '2024-04-30', 'SAMPLE-REF-0012'),
  (5,  'TF40017',  '2025-04-01', '2028-03-31', 'SAMPLE-REF-0013'),
  (5,  'TF40018',  '2025-11-01', '2028-10-31', 'SAMPLE-REF-0014'),
  (5,  'TF40019',  '2026-05-01', '2029-04-30', 'SAMPLE-REF-0015'),
  (6,  'MKZ1101',  '2025-06-01', '2027-05-31', 'SAMPLE-REF-0016'),
  (6,  'MKZ1102',  '2026-01-15', '2028-01-14', 'SAMPLE-REF-0017'),
  (7,  'TRF7701',  '2025-02-01', '2028-01-31', 'SAMPLE-REF-0018'),
  (7,  'TRF7702',  '2025-10-01', '2028-09-30', 'SAMPLE-REF-0019'),
  (7,  'TRF7703',  '2026-07-01', '2029-06-30', 'SAMPLE-REF-0020'),
  (8,  'PCZ0310',  '2025-03-10', '2028-03-09', 'SAMPLE-REF-0021'),
  (8,  'PCZ0311',  '2026-03-10', '2029-03-09', 'SAMPLE-REF-0022'),
  (9,  'PRD5501',  '2025-01-01', '2027-12-31', 'SAMPLE-REF-0023'),
  (9,  'PRD5502',  '2025-12-01', '2028-11-30', 'SAMPLE-REF-0024'),
  (9,  'PRD5490',  '2021-11-01', '2024-10-31', 'SAMPLE-REF-0025'),
  (10, 'EXS1001',  '2025-05-15', '2028-05-14', 'SAMPLE-REF-0026'),
  (10, 'EXS1002',  '2026-02-15', '2029-02-14', 'SAMPLE-REF-0027'),
  (10, 'EXS1003',  '2026-08-01', '2029-07-31', 'SAMPLE-REF-0028'),
  (11, 'FCT8801',  '2025-09-01', '2027-08-31', 'SAMPLE-REF-0029'),
  (11, 'FCT8802',  '2026-04-01', '2028-03-31', 'SAMPLE-REF-0030'),
  (12, 'DMS5001',  '2025-07-01', '2028-06-30', 'SAMPLE-REF-0031'),
  (12, 'DMS5002',  '2026-01-01', '2028-12-31', 'SAMPLE-REF-0032'),
  (13, 'SPS1201',  '2025-10-01', '2027-09-30', 'SAMPLE-REF-0033'),
  (13, 'SPS1202',  '2026-05-01', '2028-04-30', 'SAMPLE-REF-0034'),
  (13, 'SPS1199',  NULL,         '2027-03-31', 'SAMPLE-REF-0035'),
  (14, 'PTS1501',  '2025-08-01', '2027-07-31', 'SAMPLE-REF-0036'),
  (14, 'PTS1502',  '2026-03-01', '2028-02-29', 'SAMPLE-REF-0037'),
  (15, 'SCR0101',  '2025-04-01', '2027-03-31', 'SAMPLE-REF-0038'),
  (15, 'SCR0102',  '2026-02-01', '2028-01-31', 'SAMPLE-REF-0039'),
  (15, 'SCR0099',  NULL,         NULL,         'SAMPLE-REF-0040'),
  (16, 'DHL1001',  '2025-06-01', '2027-05-31', 'SAMPLE-REF-0041'),
  (16, 'DHL1002',  '2026-06-01', '2028-05-31', 'SAMPLE-REF-0042');
