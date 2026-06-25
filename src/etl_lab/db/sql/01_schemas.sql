-- Four-schema separation: source (psa), warehouse (dwh), data mart (dm),
-- operational/metadata (etl). Pipeline data flows psa -> dwh -> dm; etl
-- carries the run log, stage audit, and helper functions.
CREATE SCHEMA IF NOT EXISTS psa;
CREATE SCHEMA IF NOT EXISTS dwh;
CREATE SCHEMA IF NOT EXISTS dm;
CREATE SCHEMA IF NOT EXISTS etl;
