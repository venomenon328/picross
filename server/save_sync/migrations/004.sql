-- The v3 protocol stores rows under a slash-prefixed key, outside the v2 space grammar.
CREATE TABLE help_uses (
    account_id uuid NOT NULL, progress_space text NOT NULL, puzzle_id text NOT NULL,
    attempt_id uuid NOT NULL, operation_id uuid NOT NULL, kind text NOT NULL CHECK(kind IN ('check','reveal')),
    PRIMARY KEY(account_id, progress_space, operation_id),
    FOREIGN KEY(account_id, progress_space, puzzle_id) REFERENCES puzzles ON DELETE CASCADE
);
CREATE INDEX help_by_attempt ON help_uses(account_id, progress_space, puzzle_id, attempt_id);
ALTER TABLE attempt_highs ADD COLUMN completion_uses jsonb;
UPDATE instance SET version=4 WHERE singleton AND version=3;
