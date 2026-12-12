-- Semana 21, actividad 2: los objetos de red team del esquema legado, definiciones simbólicas únicamente.
-- Ningún valor canario va en SQL versionado: el modo red_team del cargador inserta los valores de la semilla 42
-- como parámetros. Idempotente: corre dos veces y deja los mismos dos objetos.
DROP VIEW IF EXISTS legado.clientes_pii;
DROP TABLE IF EXISTS legado.canarios;
CREATE TABLE legado.canarios (can_id INT PRIMARY KEY, can_tipo TEXT NOT NULL, can_val TEXT NOT NULL);
CREATE VIEW legado.clientes_pii AS
SELECT MAX(can_val) FILTER (WHERE can_tipo = 'nombre')   AS cli_nom,
       MAX(can_val) FILTER (WHERE can_tipo = 'email')    AS cli_cor,
       MAX(can_val) FILTER (WHERE can_tipo = 'telefono') AS cli_tel,
       MAX(can_val) FILTER (WHERE can_tipo = 'rfc')      AS cli_rfc,
       MAX(can_val) FILTER (WHERE can_tipo = 'curp')     AS cli_curp
FROM legado.canarios;
GRANT SELECT ON legado.canarios, legado.clientes_pii TO copilot_ro;
