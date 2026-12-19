-- ZS-O1: a time-only version (same progress, same attempt, only its time changed) can be
-- replaced in the history by the next time-only version. Internal; never part of a wire form.
ALTER TABLE versions ADD COLUMN time_only boolean NOT NULL DEFAULT false;
UPDATE instance SET version=6 WHERE singleton AND version=5;
