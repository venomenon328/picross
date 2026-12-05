-- The empty key is reserved for the original v1 routes.
ALTER TABLE versions DROP CONSTRAINT versions_account_id_puzzle_id_fkey;
ALTER TABLE candidates DROP CONSTRAINT candidates_account_id_puzzle_id_fkey;
ALTER TABLE puzzles DROP CONSTRAINT puzzles_pkey;
ALTER TABLE versions DROP CONSTRAINT versions_pkey;
ALTER TABLE puzzles ADD COLUMN progress_space text COLLATE "C" NOT NULL DEFAULT '';
ALTER TABLE versions ADD COLUMN progress_space text COLLATE "C" NOT NULL DEFAULT '';
ALTER TABLE candidates ADD COLUMN progress_space text COLLATE "C" NOT NULL DEFAULT '';
ALTER TABLE puzzles ADD PRIMARY KEY(account_id, progress_space, puzzle_id);
ALTER TABLE versions ADD PRIMARY KEY(account_id, progress_space, puzzle_id, server_revision);
ALTER TABLE versions ADD FOREIGN KEY(account_id, progress_space, puzzle_id) REFERENCES puzzles ON DELETE CASCADE;
ALTER TABLE candidates ADD FOREIGN KEY(account_id, progress_space, puzzle_id) REFERENCES puzzles ON DELETE CASCADE;
ALTER TABLE puzzles ADD COLUMN best_stars smallint NOT NULL DEFAULT 0 CHECK(best_stars BETWEEN 0 AND 3);
CREATE TABLE attempt_highs (
    account_id uuid NOT NULL, progress_space text NOT NULL, puzzle_id text NOT NULL,
    attempt_id uuid NOT NULL, help_count bigint NOT NULL CHECK(help_count >= 0),
    PRIMARY KEY(account_id, progress_space, puzzle_id, attempt_id),
    FOREIGN KEY(account_id, progress_space, puzzle_id) REFERENCES puzzles ON DELETE CASCADE
);
CREATE TABLE space_devices (
    device_id uuid NOT NULL REFERENCES devices, progress_space text NOT NULL,
    last_request_seq bigint NOT NULL DEFAULT 0, request_hash bytea, response_status integer,
    response_body text, needs_inventory boolean NOT NULL DEFAULT true,
    PRIMARY KEY(device_id, progress_space)
);
UPDATE instance SET version=3 WHERE singleton AND version=2;
