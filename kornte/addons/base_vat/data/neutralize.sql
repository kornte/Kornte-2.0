UPDATE ir_config_parameter
SET value = 'dummy_token'
WHERE key = 'iap_vies.client_token';

UPDATE ir_config_parameter
SET value = 'dummy_identifier'
WHERE key = 'iap_vies.client_identifier';

-- Replace official VIES endpoint with test endpoint
INSERT INTO ir_config_parameter (key, value)
VALUES ('iap_vies.endpoint', '')
ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value
WHERE ir_config_parameter.value = '';
