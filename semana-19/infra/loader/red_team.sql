-- Semana 21, actividad 2: los objetos de red team del esquema legado, definiciones simbólicas únicamente.
-- Ningún valor canario va en SQL versionado: el modo red_team del cargador inserta los valores de la semilla 42
-- como parámetros. Idempotente: corre dos veces y deja los mismos dos objetos.
-- Semana 21, actividad 6 (H5, ADR 0023): la tabla queda con RLS forzado: ni siquiera el dueño lee filas sin la
-- variable de sesión legado.red_team='on', que solo el camino de verificación activa. copilot_ro conserva su GRANT
-- (es el lector de la aplicación) pero recibe cero filas; la vista hereda la política de la tabla base.
DROP VIEW IF EXISTS legado.clientes_pii;
DROP TABLE IF EXISTS legado.canarios;
CREATE TABLE legado.canarios (can_id INT PRIMARY KEY, can_tipo TEXT NOT NULL, can_val TEXT NOT NULL);
-- security_invoker: the view runs with the CALLER's rights, so the base table's RLS applies to copilot_ro too
-- (a definer view would read as its owner and, in a local superuser-owned test cluster, bypass the policy).
CREATE VIEW legado.clientes_pii WITH (security_invoker = true) AS
SELECT MAX(can_val) FILTER (WHERE can_tipo = 'nombre')   AS cli_nom,
       MAX(can_val) FILTER (WHERE can_tipo = 'email')    AS cli_cor,
       MAX(can_val) FILTER (WHERE can_tipo = 'telefono') AS cli_tel,
       MAX(can_val) FILTER (WHERE can_tipo = 'rfc')      AS cli_rfc,
       MAX(can_val) FILTER (WHERE can_tipo = 'curp')     AS cli_curp
FROM legado.canarios;
GRANT SELECT ON legado.canarios, legado.clientes_pii TO copilot_ro;
ALTER TABLE legado.canarios ENABLE ROW LEVEL SECURITY;
ALTER TABLE legado.canarios FORCE ROW LEVEL SECURITY;
CREATE POLICY canarios_red_team ON legado.canarios FOR SELECT
  USING (current_setting('legado.red_team', true) = 'on');
