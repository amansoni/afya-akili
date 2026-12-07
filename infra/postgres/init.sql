-- PostgreSQL initialization for AfyaAkili FHIR Store, Analytics, and Audit Logs

-- Create extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "hstore";
CREATE EXTENSION IF NOT EXISTS "jsonb_plpython3u";

-- Create schemas
CREATE SCHEMA IF NOT EXISTS fhir;
CREATE SCHEMA IF NOT EXISTS analytics;
CREATE SCHEMA IF NOT EXISTS audit;
CREATE SCHEMA IF NOT EXISTS keycloak;

-- ============================================================================
-- FHIR Resource Tables (HL7 FHIR R4)
-- ============================================================================

CREATE TABLE fhir.patients (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    fhir_id VARCHAR(255) UNIQUE NOT NULL,
    national_id VARCHAR(100),
    msisdn_hash CHAR(64),  -- SHA-256 hash of phone number
    given_name VARCHAR(255),
    family_name VARCHAR(255),
    date_of_birth DATE,
    gender VARCHAR(10),
    org_unit_id VARCHAR(50),  -- DHIS2 OrgUnit for patient location
    tier_level INT DEFAULT 1,  -- 1=Household, 2=CHW Area, 3=PHC, 4=Psychiatric Hub
    shared_phone BOOLEAN DEFAULT FALSE,
    metadata JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_patients_fhir_id ON fhir.patients(fhir_id);
CREATE INDEX idx_patients_msisdn_hash ON fhir.patients(msisdn_hash);
CREATE INDEX idx_patients_org_unit ON fhir.patients(org_unit_id);

CREATE TABLE fhir.observations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    fhir_id VARCHAR(255) UNIQUE NOT NULL,
    patient_id UUID NOT NULL REFERENCES fhir.patients(id) ON DELETE CASCADE,
    observation_type VARCHAR(100),  -- phq9, gad7, item9_selfharm, etc.
    value_integer INT,
    value_string TEXT,
    effective_datetime TIMESTAMP,
    status VARCHAR(50),  -- final, preliminary
    triage_tier INT,  -- 1=Low risk, 2=Moderate, 3=High/Crisis
    metadata JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_observations_patient ON fhir.observations(patient_id);
CREATE INDEX idx_observations_type ON fhir.observations(observation_type);
CREATE INDEX idx_observations_datetime ON fhir.observations(effective_datetime DESC);

CREATE TABLE fhir.encounters (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    fhir_id VARCHAR(255) UNIQUE NOT NULL,
    patient_id UUID NOT NULL REFERENCES fhir.patients(id) ON DELETE CASCADE,
    encounter_type VARCHAR(100),  -- ussd_screening, in_clinic_visit, home_visit
    org_unit_id VARCHAR(50),
    start_time TIMESTAMP,
    end_time TIMESTAMP,
    provider_id VARCHAR(100),
    status VARCHAR(50),
    chief_complaint TEXT,
    assessment JSONB,
    plan JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_encounters_patient ON fhir.encounters(patient_id);
CREATE INDEX idx_encounters_datetime ON fhir.encounters(start_time DESC);

CREATE TABLE fhir.conditions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    fhir_id VARCHAR(255) UNIQUE NOT NULL,
    patient_id UUID NOT NULL REFERENCES fhir.patients(id) ON DELETE CASCADE,
    snomed_code VARCHAR(50),  -- ICD-10 or SNOMED CT codes
    condition_name VARCHAR(255),
    onset_date DATE,
    status VARCHAR(50),  -- active, resolved
    metadata JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_conditions_patient ON fhir.conditions(patient_id);

CREATE TABLE fhir.referrals (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    fhir_id VARCHAR(255) UNIQUE NOT NULL,
    patient_id UUID NOT NULL REFERENCES fhir.patients(id) ON DELETE CASCADE,
    referred_from_org_unit VARCHAR(50),
    referred_to_org_unit VARCHAR(50),
    reason_for_referral TEXT,
    priority VARCHAR(50),  -- routine, urgent, emergency
    status VARCHAR(50),  -- pending, accepted, rejected, completed
    reference_no VARCHAR(100),
    metadata JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_referrals_patient ON fhir.referrals(patient_id);
CREATE INDEX idx_referrals_status ON fhir.referrals(status);

-- ============================================================================
-- Analytics Tables (CHT Sync & Aggregations)
-- ============================================================================

CREATE TABLE analytics.monthly_metrics (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_unit_id VARCHAR(50) NOT NULL,
    year_month DATE NOT NULL,
    screenings_completed INT DEFAULT 0,
    phq9_cases INT DEFAULT 0,
    gad7_cases INT DEFAULT 0,
    crisis_referrals INT DEFAULT 0,
    counseling_sessions INT DEFAULT 0,
    medication_adherence_pct DECIMAL(5,2),
    metadata JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(org_unit_id, year_month)
);
CREATE INDEX idx_monthly_metrics_org_unit ON analytics.monthly_metrics(org_unit_id);
CREATE INDEX idx_monthly_metrics_date ON analytics.monthly_metrics(year_month DESC);

CREATE TABLE analytics.stock_levels (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    org_unit_id VARCHAR(50) NOT NULL,
    medication_name VARCHAR(255),
    quantity_on_hand INT,
    quantity_allocated INT,
    days_supply INT,
    reorder_point INT,
    last_stock_in TIMESTAMP,
    last_stock_out TIMESTAMP,
    metadata JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_stock_org_unit ON analytics.stock_levels(org_unit_id);
CREATE INDEX idx_stock_medication ON analytics.stock_levels(medication_name);

-- ============================================================================
-- Audit & Logging Tables
-- ============================================================================

CREATE TABLE audit.events (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    event_type VARCHAR(100),  -- patient_access, data_export, settings_change, crisis_alert
    entity_type VARCHAR(100),  -- patient, observation, referral
    entity_id UUID,
    actor_id VARCHAR(100),  -- user, system, automation
    actor_role VARCHAR(50),
    changes JSONB,
    ip_address INET,
    user_agent TEXT,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_audit_events_timestamp ON audit.events(timestamp DESC);
CREATE INDEX idx_audit_events_entity ON audit.events(entity_type, entity_id);
CREATE INDEX idx_audit_events_actor ON audit.events(actor_id);

CREATE TABLE audit.access_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id VARCHAR(100),
    resource_path TEXT,
    method VARCHAR(10),
    status_code INT,
    response_time_ms INT,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_access_logs_timestamp ON audit.access_logs(timestamp DESC);
CREATE INDEX idx_access_logs_user ON audit.access_logs(user_id);

-- ============================================================================
-- Keycloak (OAuth2/OIDC Identity Provider)
-- ============================================================================

CREATE TABLE IF NOT EXISTS keycloak.realm (
    id VARCHAR(36) PRIMARY KEY,
    name VARCHAR(255) UNIQUE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- Grants & Roles
-- ============================================================================

GRANT USAGE ON SCHEMA fhir, analytics, audit TO postgres;
GRANT USAGE ON SCHEMA public TO postgres;
GRANT CREATE ON SCHEMA fhir, analytics, audit TO postgres;
