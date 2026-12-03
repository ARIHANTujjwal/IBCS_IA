CREATE TABLE IF NOT EXISTS Project (
    project_id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    requested_count INTEGER NOT NULL CHECK (requested_count >= 1)
);

CREATE TABLE IF NOT EXISTS Image (
    image_id INTEGER PRIMARY KEY,
    project_id INTEGER NOT NULL REFERENCES Project(project_id) ON DELETE CASCADE,
    position INTEGER NOT NULL CHECK (position BETWEEN 1 AND 10),
    original_name TEXT NOT NULL,
    corrected_text TEXT NOT NULL,
    UNIQUE (project_id, position)
);

CREATE TABLE IF NOT EXISTS Sentence (
    sentence_id INTEGER PRIMARY KEY,
    image_id INTEGER NOT NULL REFERENCES Image(image_id) ON DELETE CASCADE,
    position INTEGER NOT NULL CHECK (position >= 1),
    text TEXT NOT NULL,
    keep_flag INTEGER NOT NULL DEFAULT 1 CHECK (keep_flag IN (0, 1)),
    score REAL NOT NULL DEFAULT 0 CHECK (score >= 0),
    UNIQUE (image_id, position)
);

CREATE TABLE IF NOT EXISTS Note (
    project_id INTEGER NOT NULL REFERENCES Project(project_id) ON DELETE CASCADE,
    position INTEGER NOT NULL CHECK (position >= 1),
    sentence_id INTEGER NOT NULL UNIQUE REFERENCES Sentence(sentence_id) ON DELETE CASCADE,
    PRIMARY KEY (project_id, position)
);
