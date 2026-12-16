-- Koantek Skill & Knowledge Matchmaker - core schema.
-- Tables are created in the schema selected by search_path (DB_SCHEMA).

-- A consultant is created automatically the first time a workspace user signs in.
CREATE TABLE consultants (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email         VARCHAR(320) NOT NULL,
    display_name  VARCHAR(120) NOT NULL,
    title         VARCHAR(120),
    timezone      VARCHAR(64),
    region        VARCHAR(64),
    bio           TEXT,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX uq_consultants_email ON consultants (lower(email));

-- Shared skill catalogue (case-insensitive unique names).
CREATE TABLE skills (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name        VARCHAR(80) NOT NULL,
    category    VARCHAR(60) NOT NULL DEFAULT 'Other',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX uq_skills_name ON skills (lower(name));

-- Consultant <-> Skill (many-to-many) with self-assessed proficiency.
CREATE TABLE consultant_skills (
    consultant_id     UUID NOT NULL REFERENCES consultants(id) ON DELETE CASCADE,
    skill_id          UUID NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
    proficiency       SMALLINT NOT NULL CHECK (proficiency BETWEEN 1 AND 5),
    years_experience  SMALLINT NOT NULL DEFAULT 0 CHECK (years_experience BETWEEN 0 AND 50),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consultant_id, skill_id)
);
CREATE INDEX ix_consultant_skills_skill ON consultant_skills (skill_id, proficiency DESC);

-- A client engagement ("island").
CREATE TABLE projects (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name         VARCHAR(150) NOT NULL,
    client_name  VARCHAR(150) NOT NULL,
    industry     VARCHAR(80),
    description  TEXT,
    status       VARCHAR(20) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'completed')),
    start_date   DATE,
    end_date     DATE,
    created_by   UUID REFERENCES consultants(id) ON DELETE SET NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_projects_dates CHECK (end_date IS NULL OR start_date IS NULL OR end_date >= start_date)
);
CREATE INDEX ix_projects_status ON projects (status);

-- Project <-> Consultant (many-to-many): who is staffed on which engagement.
CREATE TABLE project_members (
    project_id     UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    consultant_id  UUID NOT NULL REFERENCES consultants(id) ON DELETE CASCADE,
    role           VARCHAR(80),
    joined_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (project_id, consultant_id)
);
CREATE INDEX ix_project_members_consultant ON project_members (consultant_id);

-- Project <-> Skill (many-to-many): the engagement's tech stack.
CREATE TABLE project_skills (
    project_id  UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    skill_id    UUID NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
    PRIMARY KEY (project_id, skill_id)
);
CREATE INDEX ix_project_skills_skill ON project_skills (skill_id);

-- Asynchronous knowledge-sharing session / technical review request between two consultants.
CREATE TABLE knowledge_requests (
    id                   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    requester_id         UUID NOT NULL REFERENCES consultants(id) ON DELETE CASCADE,
    recipient_id         UUID NOT NULL REFERENCES consultants(id) ON DELETE CASCADE,
    skill_id             UUID REFERENCES skills(id) ON DELETE SET NULL,
    project_id           UUID REFERENCES projects(id) ON DELETE SET NULL,
    request_type         VARCHAR(20) NOT NULL CHECK (request_type IN ('session', 'review')),
    topic                VARCHAR(200) NOT NULL,
    message              TEXT NOT NULL,
    preferred_timeframe  VARCHAR(120),
    status               VARCHAR(20) NOT NULL DEFAULT 'pending'
                         CHECK (status IN ('pending', 'accepted', 'declined', 'completed', 'cancelled')),
    response_note        TEXT,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    responded_at         TIMESTAMPTZ,
    CONSTRAINT ck_requests_not_self CHECK (requester_id <> recipient_id)
);
CREATE INDEX ix_requests_recipient ON knowledge_requests (recipient_id, status);
CREATE INDEX ix_requests_requester ON knowledge_requests (requester_id, status);
