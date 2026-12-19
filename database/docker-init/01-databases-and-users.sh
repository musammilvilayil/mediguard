#!/bin/bash
# Runs once, when the MySQL data volume is first created.
#   mediguard_db    the six application tables
#   mediguard_meta  Alembic's version table only, so mediguard_db holds exactly six tables
set -eu

MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql --protocol=socket -uroot <<SQL
CREATE DATABASE IF NOT EXISTS mediguard_db CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE DATABASE IF NOT EXISTS mediguard_meta CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

CREATE USER IF NOT EXISTS 'mediguard_migrator'@'%' IDENTIFIED BY '${MYSQL_MIGRATOR_PASSWORD}';
GRANT ALL PRIVILEGES ON mediguard_db.* TO 'mediguard_migrator'@'%';
GRANT ALL PRIVILEGES ON mediguard_meta.* TO 'mediguard_migrator'@'%';

CREATE USER IF NOT EXISTS 'mediguard_app'@'%' IDENTIFIED BY '${MYSQL_APP_PASSWORD}';
GRANT SELECT, INSERT, UPDATE, DELETE ON mediguard_db.* TO 'mediguard_app'@'%';
SQL
