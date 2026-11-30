-- Runs once, when the PostgreSQL volume is first created: a separate
-- database for integration tests, so tests never see development data.
CREATE DATABASE endurance_test;
