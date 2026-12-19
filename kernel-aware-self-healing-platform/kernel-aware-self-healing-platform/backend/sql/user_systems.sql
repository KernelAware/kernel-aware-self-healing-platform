-- Relationship table used to find every system assigned to each user.
-- The systems table already exists and is represented by app/models/user_rules/systems.py.

CREATE TABLE IF NOT EXISTS user_systems (
    id BIGSERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL,
    system_id BIGINT NOT NULL,
    CONSTRAINT fk_user_systems_user
        FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE CASCADE,
    CONSTRAINT fk_user_systems_system
        FOREIGN KEY (system_id) REFERENCES systems (id) ON DELETE CASCADE,
    CONSTRAINT uq_user_systems_user_system UNIQUE (user_id, system_id)
);

CREATE INDEX IF NOT EXISTS ix_user_systems_user_id ON user_systems (user_id);
CREATE INDEX IF NOT EXISTS ix_user_systems_system_id ON user_systems (system_id);
