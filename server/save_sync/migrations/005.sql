-- Attempt time for the v4 routes. v3 rows, receipts and device watermarks stay unchanged.
ALTER TABLE versions ADD COLUMN attempt_time jsonb;
ALTER TABLE candidates ADD COLUMN attempt_time jsonb;
CREATE TABLE attempt_times (
    account_id uuid NOT NULL, progress_space text NOT NULL, puzzle_id text NOT NULL,
    attempt_id uuid NOT NULL, state jsonb NOT NULL,
    PRIMARY KEY(account_id, progress_space, puzzle_id, attempt_id),
    FOREIGN KEY(account_id, progress_space, puzzle_id) REFERENCES puzzles ON DELETE CASCADE
);
-- Append only. Exactly one booked completion per attempt UUID.
CREATE TABLE completions (
    account_id uuid NOT NULL, progress_space text NOT NULL, puzzle_id text NOT NULL,
    attempt_id uuid NOT NULL, definition_revision bigint NOT NULL CHECK(definition_revision >= 1),
    first_solution boolean NOT NULL, incomplete boolean NOT NULL, start_unix bigint CHECK(start_unix >= 0),
    active_ms bigint NOT NULL CHECK(active_ms >= 0), end_unix bigint NOT NULL CHECK(end_unix >= 0),
    checks bigint NOT NULL CHECK(checks >= 0), reveals bigint NOT NULL CHECK(reveals >= 0),
    stars smallint NOT NULL CHECK(stars BETWEEN 1 AND 3), device_id uuid NOT NULL,
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    CHECK((start_unix IS NULL) = incomplete),
    PRIMARY KEY(account_id, progress_space, puzzle_id, attempt_id),
    FOREIGN KEY(account_id, progress_space, puzzle_id) REFERENCES puzzles ON DELETE CASCADE
);
UPDATE instance SET version=5 WHERE singleton AND version=4;
