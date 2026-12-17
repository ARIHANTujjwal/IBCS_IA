CREATE TABLE IF NOT EXISTS project (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    subject TEXT NOT NULL,
    topic TEXT NOT NULL,
    requested INTEGER NOT NULL DEFAULT 2 CHECK(requested > 0),
    version INTEGER NOT NULL DEFAULT 0,
    updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS image (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES project(id) ON DELETE CASCADE,
    position INTEGER NOT NULL CHECK(position BETWEEN 1 AND 10),
    name TEXT NOT NULL,
    content BLOB NOT NULL,
    raw TEXT NOT NULL,
    corrected TEXT NOT NULL,
    state TEXT NOT NULL CHECK(state IN ('ready', 'empty', 'error')),
    UNIQUE(project_id, position)
);

CREATE TABLE IF NOT EXISTS sentence (
    id INTEGER PRIMARY KEY,
    image_id INTEGER NOT NULL REFERENCES image(id) ON DELETE CASCADE,
    position INTEGER NOT NULL CHECK(position > 0),
    text TEXT NOT NULL,
    keep INTEGER NOT NULL DEFAULT 1 CHECK(keep IN (0, 1)),
    score REAL NOT NULL DEFAULT 0 CHECK(score >= 0),
    UNIQUE(image_id, position)
);

CREATE TABLE IF NOT EXISTS note (
    project_id INTEGER NOT NULL REFERENCES project(id) ON DELETE CASCADE,
    position INTEGER NOT NULL CHECK(position > 0),
    sentence_id INTEGER NOT NULL UNIQUE REFERENCES sentence(id) ON DELETE CASCADE,
    PRIMARY KEY(project_id, position)
);
