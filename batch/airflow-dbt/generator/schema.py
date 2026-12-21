CREATE_TABLES = """
CREATE TABLE IF NOT EXISTS users (
    id          TEXT        PRIMARY KEY,
    email       TEXT        UNIQUE NOT NULL,
    is_premium  BOOLEAN     NOT NULL DEFAULT false,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS personas (
    id                      TEXT        PRIMARY KEY,
    name                    TEXT        NOT NULL,
    category                TEXT        NOT NULL,
    system_prompt           TEXT        NOT NULL,
    base_template_modifiers TEXT,
    is_active               BOOLEAN     NOT NULL DEFAULT true,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE SEQUENCE IF NOT EXISTS generated_tasks_id_seq;
CREATE TABLE IF NOT EXISTS generated_tasks (
    id          INTEGER     PRIMARY KEY DEFAULT nextval('generated_tasks_id_seq'),
    persona_id  TEXT        NOT NULL REFERENCES personas(id) ON DELETE CASCADE,
    day_number  INTEGER     NOT NULL,
    title       TEXT        NOT NULL,
    description TEXT        NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (persona_id, day_number)
);

CREATE SEQUENCE IF NOT EXISTS user_activity_id_seq;
CREATE TABLE IF NOT EXISTS user_activity (
    id          INTEGER     PRIMARY KEY DEFAULT nextval('user_activity_id_seq'),
    user_id     TEXT        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    persona_id  TEXT        NOT NULL REFERENCES personas(id) ON DELETE CASCADE,
    day_number  INTEGER     NOT NULL,
    completed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS _elt_watermarks (
    table_name        TEXT        PRIMARY KEY,
    last_extracted_at TIMESTAMPTZ NOT NULL DEFAULT '1970-01-01 00:00:00+00'
);

CREATE INDEX IF NOT EXISTS idx_users_updated_at            ON users (updated_at);
CREATE INDEX IF NOT EXISTS idx_personas_updated_at         ON personas (updated_at);
CREATE INDEX IF NOT EXISTS idx_generated_tasks_created_at  ON generated_tasks (created_at);
CREATE INDEX IF NOT EXISTS idx_user_activity_completed_at  ON user_activity (completed_at);
CREATE INDEX IF NOT EXISTS idx_user_activity_user_id       ON user_activity (user_id);
"""

INIT_WATERMARKS = """
INSERT INTO _elt_watermarks (table_name)
VALUES ('users'), ('personas'), ('generated_tasks'), ('user_activity')
ON CONFLICT DO NOTHING
"""
