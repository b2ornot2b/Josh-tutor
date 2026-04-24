-- Josh Tutor — student-state schema
-- SQLite; aiosqlite for async access. Single household in v1 (Joshua is row #1).
-- All timestamps are UTC ISO-8601 strings for portability + human debuggability.

PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

-- ----------------------------------------------------------------------------
-- Students (household size: ~1 in v1; schema anticipates parent/teacher later)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS students (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    grade         INTEGER NOT NULL DEFAULT 8,
    board         TEXT NOT NULL DEFAULT 'CBSE',
    created_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    preferences   TEXT NOT NULL DEFAULT '{}'         -- JSON: TTS voice, font size, etc.
);

-- ----------------------------------------------------------------------------
-- Concepts (the atomic unit of progression; ~4-10 per chapter)
-- Populated by Wave 2A's concept decomposition service.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS concepts (
    id            TEXT PRIMARY KEY,                   -- slug: 'science.ch3.pressure'
    subject       TEXT NOT NULL,                      -- 'science', 'math', ...
    chapter       INTEGER NOT NULL,
    chapter_title TEXT,
    slug          TEXT NOT NULL,                      -- 'pressure'
    title         TEXT NOT NULL,                      -- 'What is pressure?'
    summary       TEXT,                               -- one-paragraph concept description
    prerequisites TEXT NOT NULL DEFAULT '[]',         -- JSON array of concept ids
    order_index   INTEGER NOT NULL DEFAULT 0,         -- order within chapter
    created_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
CREATE INDEX IF NOT EXISTS idx_concepts_subject_chapter
    ON concepts(subject, chapter, order_index);

-- ----------------------------------------------------------------------------
-- Mastery (one row per student × concept — per-concept progress, not per-chapter)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS mastery (
    student_id         INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    concept_id         TEXT NOT NULL REFERENCES concepts(id) ON DELETE CASCADE,
    score              REAL NOT NULL DEFAULT 0.0,     -- 0.0 .. 1.0
    attempts           INTEGER NOT NULL DEFAULT 0,
    last_correct       INTEGER NOT NULL DEFAULT 0,    -- 0/1
    -- SM-2 spaced-repetition state (Wave 3C)
    ease               REAL NOT NULL DEFAULT 2.5,
    interval_days      INTEGER NOT NULL DEFAULT 0,
    due_at             TEXT,                           -- ISO-8601; NULL = not scheduled
    unlocked           INTEGER NOT NULL DEFAULT 0,    -- 0/1 (passed mastery gate)
    updated_at         TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    PRIMARY KEY (student_id, concept_id)
);
CREATE INDEX IF NOT EXISTS idx_mastery_due
    ON mastery(student_id, due_at);

-- ----------------------------------------------------------------------------
-- Sessions (one row per session on the kiosk / PWA)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS sessions (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id    INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    started_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    ended_at      TEXT,
    surface       TEXT NOT NULL DEFAULT 'kiosk',     -- 'kiosk' | 'pwa'
    summary       TEXT                                -- short text summary (Wave 2)
);
CREATE INDEX IF NOT EXISTS idx_sessions_student_started
    ON sessions(student_id, started_at DESC);

-- ----------------------------------------------------------------------------
-- Curiosity log (Joshua's "random question" thread, carried across sessions)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS curiosity (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id    INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    question      TEXT NOT NULL,
    answer        TEXT,
    related_concept_id TEXT REFERENCES concepts(id) ON DELETE SET NULL,
    created_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

-- ----------------------------------------------------------------------------
-- Streaks (one row per student, updated daily)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS streaks (
    student_id    INTEGER PRIMARY KEY REFERENCES students(id) ON DELETE CASCADE,
    current_days  INTEGER NOT NULL DEFAULT 0,
    longest_days  INTEGER NOT NULL DEFAULT 0,
    last_day      TEXT                                -- YYYY-MM-DD of last active day
);

-- ----------------------------------------------------------------------------
-- School logs — what Joshua's teacher covered in class each day
-- Populated by Joshua (typed free text, optionally tagged by subject).
-- Linked concepts are resolved by the LLM after save and cached in concept_ids.
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS school_logs (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id    INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    log_date      TEXT NOT NULL,                    -- YYYY-MM-DD (local day)
    subject       TEXT,                              -- optional 'math' | 'science' | ...
    topic         TEXT,                              -- short header (chapter, section)
    notes         TEXT,                              -- longer free-form notes
    concept_ids   TEXT NOT NULL DEFAULT '[]',       -- JSON array of linked concept ids
    link_status   TEXT NOT NULL DEFAULT 'pending',  -- 'pending' | 'linked' | 'failed' | 'empty'
    created_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);
CREATE INDEX IF NOT EXISTS idx_school_logs_student_date
    ON school_logs(student_id, log_date DESC);

-- ----------------------------------------------------------------------------
-- Seed: Joshua as the default student
-- ----------------------------------------------------------------------------
INSERT INTO students (id, name, grade, board)
SELECT 1, 'Joshua', 8, 'CBSE'
WHERE NOT EXISTS (SELECT 1 FROM students WHERE id = 1);

INSERT INTO streaks (student_id, current_days, longest_days)
SELECT 1, 0, 0
WHERE NOT EXISTS (SELECT 1 FROM streaks WHERE student_id = 1);
