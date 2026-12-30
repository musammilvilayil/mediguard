-- Written by scripts/write_seeds.py. Do not change it by hand.
-- Records of the source SAMPLE, manufacturers that start with SAMPLE and batches with a reference
-- code that starts with SAMPLE are DEMONSTRATION DATA. All others name their official source.
USE mediguard_db;
SET NAMES utf8mb4;

INSERT INTO `medicine_qr_codes` (`qr_id`, `medicine_id`, `batch_id`, `gtin`, `serial_number`, `code_text`, `code_key`, `is_active`, `note`) VALUES
(1, 1, NULL, '09520000000011', NULL, NULL, '09520000000011||', 1, 'Demonstration code of the product'),
(2, 2, NULL, '09520000000028', NULL, NULL, '09520000000028||', 1, 'Demonstration code of the product'),
(3, 3, NULL, '09520000000035', NULL, NULL, '09520000000035||', 1, 'Demonstration code of the product'),
(4, 4, NULL, '09520000000042', NULL, NULL, '09520000000042||', 1, 'Demonstration code of the product'),
(5, 5, NULL, '09520000000059', NULL, NULL, '09520000000059||', 1, 'Demonstration code of the product'),
(6, 6, NULL, '09520000000066', NULL, NULL, '09520000000066||', 1, 'Demonstration code of the product'),
(7, 7, NULL, '09520000000073', NULL, NULL, '09520000000073||', 1, 'Demonstration code of the product'),
(8, 8, NULL, '09520000000080', NULL, NULL, '09520000000080||', 1, 'Demonstration code of the product'),
(9, 9, NULL, '09520000000097', NULL, NULL, '09520000000097||', 1, 'Demonstration code of the product'),
(10, 10, NULL, '09520000000103', NULL, NULL, '09520000000103||', 1, 'Demonstration code of the product'),
(11, 11, NULL, '09520000000110', NULL, NULL, '09520000000110||', 1, 'Demonstration code of the product'),
(12, 12, NULL, '09520000000127', NULL, NULL, '09520000000127||', 1, 'Demonstration code of the product'),
(13, 13, NULL, '09520000000134', NULL, NULL, '09520000000134||', 1, 'Demonstration code of the product'),
(14, 14, NULL, '09520000000141', NULL, NULL, '09520000000141||', 1, 'Demonstration code of the product'),
(15, 15, NULL, '09520000000158', NULL, NULL, '09520000000158||', 1, 'Demonstration code of the product'),
(16, 16, NULL, '09520000000165', NULL, NULL, '09520000000165||', 1, 'Demonstration code of the product'),
(17, 1, 1, '09520000000011', NULL, NULL, '09520000000011|SMP2401A|', 1, 'Demonstration code of a batch'),
(18, 1, 1, '09520000000011', 'DEMO0001', NULL, '09520000000011|SMP2401A|DEMO0001', 1, 'Demonstration code of one package'),
(19, 2, 5, '09520000000028', NULL, NULL, '09520000000028|SML6501|', 1, 'Demonstration code of a batch'),
(20, 3, NULL, NULL, NULL, 'MEDIGUARD-SAMPLE-DEMOXIL-250', 'text|MEDIGUARD-SAMPLE-DEMOXIL-250', 1, 'Demonstration code that does not follow GS1');
