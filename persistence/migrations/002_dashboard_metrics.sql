-- Fase 11: Tablas de ejecuciones y métricas para el dashboard de rendimiento

CREATE TABLE IF NOT EXISTS ejecuciones (
    id TEXT PRIMARY KEY,
    tipo TEXT NOT NULL CHECK (tipo IN ('secuencial', 'distribuida')),
    estado TEXT NOT NULL CHECK (estado IN ('pendiente', 'en_proceso', 'completada', 'fallida')),
    total_documentos INTEGER NOT NULL CHECK (total_documentos >= 0),
    workers INTEGER NOT NULL DEFAULT 0 CHECK (workers >= 0),
    inicio TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    fin TIMESTAMPTZ,
    duracion_segundos DOUBLE PRECISION,
    version_codigo TEXT,
    configuracion JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_ejecuciones_filtros
    ON ejecuciones (tipo, estado, total_documentos, workers, inicio DESC);

CREATE TABLE IF NOT EXISTS metricas_ejecucion (
    id TEXT PRIMARY KEY,
    ejecucion_id TEXT NOT NULL UNIQUE REFERENCES ejecuciones(id) ON DELETE CASCADE,
    procesados INTEGER NOT NULL DEFAULT 0,
    validos INTEGER NOT NULL DEFAULT 0,
    invalidos INTEGER NOT NULL DEFAULT 0,
    fallidos INTEGER NOT NULL DEFAULT 0,
    throughput DOUBLE PRECISION,
    speedup DOUBLE PRECISION,
    eficiencia DOUBLE PRECISION
);
