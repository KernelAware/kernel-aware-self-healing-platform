-- Links the organization owner to users created as members.
CREATE TABLE IF NOT EXISTS organization_members (
    id BIGSERIAL PRIMARY KEY,
    organization_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_organization_members_organization
        FOREIGN KEY (organization_id) REFERENCES users (user_id) ON DELETE CASCADE,
    CONSTRAINT fk_organization_members_member
        FOREIGN KEY (member_id) REFERENCES users (user_id) ON DELETE CASCADE,
    CONSTRAINT uq_organization_members_organization_member
        UNIQUE (organization_id, member_id)
);

CREATE INDEX IF NOT EXISTS ix_organization_members_organization_id
    ON organization_members (organization_id);
CREATE INDEX IF NOT EXISTS ix_organization_members_member_id
    ON organization_members (member_id);
