-- Patient parameter -> condition rules for POST /v1/interaction/check.
-- A rule says: "if patient.<parameter> <operator> <value>, the patient has condition <object>".
-- The condition then triggers the usual drug + disease interactions.
-- Safe to run several times.
--
-- Apply:  sqlite3 data/interactions.db < sql/001_patient_rules.sql

CREATE TABLE IF NOT EXISTS patient_rules (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    parameter  TEXT    NOT NULL,   -- Patient field: egfr, potassium_mmol, qtc_ms, age_years, pregnant, ...
    operator   TEXT    NOT NULL CHECK (operator IN ('lt', 'le', 'gt', 'ge', 'eq')),
    value      TEXT    NOT NULL,   -- number, '1'/'0' for yes/no fields, or text (sex: 'M'/'F')
    object_id  INTEGER NOT NULL REFERENCES objects(id),
    comment    TEXT
);

-- Seed: lab thresholds that define conditions already present in `objects`.
-- Review before relying on them clinically.
INSERT INTO patient_rules (parameter, operator, value, object_id, comment)
SELECT r.parameter, r.operator, r.value, o.id, r.comment
FROM (
    SELECT 'egfr' AS parameter, 'lt' AS operator, '60' AS value, 'N18' AS code,
           'ХБП С3–С5 (KDIGO): рСКФ < 60 мл/мин/1,73 м²' AS comment
    UNION ALL
    SELECT 'egfr', 'lt', '15', 'N18.5', 'ХБП С5 (KDIGO): рСКФ < 15 мл/мин/1,73 м²'
    UNION ALL
    SELECT 'potassium_mmol', 'gt', '5.0', 'E87.5', 'Гиперкалиемия: K⁺ > 5,0 ммоль/л'
) AS r
JOIN objects o ON o.name = r.code AND o.type = 'disease'
WHERE NOT EXISTS (
    SELECT 1 FROM patient_rules p
    WHERE p.parameter = r.parameter AND p.operator = r.operator
      AND p.value = r.value AND p.object_id = o.id
);
