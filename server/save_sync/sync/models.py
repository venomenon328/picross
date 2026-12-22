"""Closed wire shapes and definition-independent progress validation."""

import os
import unicodedata
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

MAX_INT = 2**53 - 1
Natural = Annotated[int, Field(ge=0, le=MAX_INT)]
Positive = Annotated[int, Field(ge=1, le=MAX_INT)]
Cell = Annotated[int, Field(ge=-1, le=MAX_INT)]
Size = Annotated[int, Field(ge=1, le=50)]
PuzzleId = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,128}$")]
Uuid = Annotated[str, Field(pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")]
Secret = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{43}$")]
Username = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{2,31}$"), AfterValidator(str.lower)]
# ZS-O2: names of synthetic time test accounts are reserved unless the service opts out explicitly.
RESERVED_PREFIX = "timetest"
_reservation = os.environ.get("SYNC_ALLOW_TIMETEST") or "0"
if _reservation not in ("0", "1"):
    raise ValueError("SYNC_ALLOW_TIMETEST must be 0 or 1")
TIMETEST_ALLOWED = _reservation == "1"


def unreserved(value: str) -> str:
    if not TIMETEST_ALLOWED and value.startswith(RESERVED_PREFIX):
        raise ValueError("reserved username")
    return value


NewUsername = Annotated[Username, AfterValidator(unreserved)]


def password_bytes(value: str) -> str:
    if len(value.encode("utf-8")) > 1024:
        raise ValueError("password byte length")
    return value


Password = Annotated[str, Field(min_length=8, max_length=128), AfterValidator(password_bytes)]

def device_label(value):
    if any(unicodedata.category(c) == "Cc" for c in value):
        raise ValueError("control character")
    return value


DeviceName = Annotated[str, Field(min_length=1, max_length=64), AfterValidator(device_label)]


class Shape(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Save(Shape):
    format: Literal["picross-progress/v1"]
    definition_id: PuzzleId
    definition_revision: Positive
    width: Size
    height: Size
    cells: list[Cell]
    undo_used: bool
    completed: bool

    @model_validator(mode="after")
    def check_cells(self):
        if len(self.cells) != self.width * self.height:
            raise ValueError("cell count")
        if len({cell for cell in self.cells if cell > 0}) > 8:
            raise ValueError("palette")
        return self


class Register(Shape):
    username: NewUsername
    password: Password
    invitation: Secret
    device_name: DeviceName


class Login(Shape):
    username: Username
    password: Password
    device_id: Uuid | None
    device_name: DeviceName


class Recover(Shape):
    username: Username
    new_password: Password
    recovery_code: Secret


class Confirm(Shape):
    password: Password


class Recovery(Shape):
    recovery_code: Secret


class Account(Shape):
    account_id: Uuid
    username: str
    device_id: Uuid
    last_request_seq: Natural


class Session(Account):
    token: Secret
    expires_at: str
    recovery_code: Secret | None


class RequestBase(Shape):
    format: Literal["picross-sync/v1"]
    request_seq: Positive
    base_server_revision: Natural


class Snapshot(RequestBase):
    operation: Literal["snapshot"]
    save: Save


class Reset(RequestBase):
    operation: Literal["reset"]
    definition_revision: Positive


class Choose(RequestBase):
    operation: Literal["resolve", "discard"]
    candidate_id: Uuid


class Restore(RequestBase):
    operation: Literal["restore"]
    history_revision: Positive


MutationRequest = Annotated[Snapshot | Reset | Choose | Restore, Field(discriminator="operation")]


class Mutation(Shape):
    format: Literal["picross-sync/v1"]
    request_seq: Positive
    outcome: Literal["applied", "conflict", "discarded", "rejected"]
    server_revision: Natural
    candidate_id: Uuid | None
    code: Literal[
        "ok",
        "conflict_saved",
        "revision_conflict",
        "candidate_missing",
        "history_missing",
        "conflict_limit",
        "storage_limit",
        "sequence_reused",
        "sequence_stale",
        "sequence_gap",
        "request_abandoned",
    ]
    sequence_consumed: bool


class Abandon(Shape):
    format: Literal["picross-request-abandon/v1"]
    request_seq: Positive
    expected_last_request_seq: Natural
    request_hash: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    puzzle_id: PuzzleId

    @model_validator(mode="after")
    def next_sequence(self):
        if self.request_seq != self.expected_last_request_seq + 1:
            raise ValueError("sequence does not follow expected checkpoint")
        return self


class Checkpoint(Shape):
    format: Literal["picross-device-checkpoint/v1"]
    account_id: Uuid
    device_id: Uuid
    last_request_seq: Natural
    last_request_hash: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")] | None
    response_status: Literal[200, 409] | None
    response_body: str | None


class Inventory(Shape):
    puzzle_id: PuzzleId
    server_revision: Natural
    conflict_count: Natural


class Entry(Shape):
    puzzle_id: PuzzleId
    definition_revision: Positive
    kind: Literal["snapshot", "reset"]
    device_id: Uuid
    device_name: DeviceName


class Summary(Entry):
    server_revision: Positive
    updated_at: str


class CandidateSummary(Entry):
    base_server_revision: Natural
    candidate_id: Uuid
    created_at: str


class Content(Shape):
    save: Save | None
    validation: Literal["progress_structure_checked"] | None


class Record(Summary, Content):
    pass


class Candidate(CandidateSummary, Content):
    pass


T = TypeVar("T")


class Page(Shape, Generic[T]):
    items: list[T]
    next_cursor: str | None


class Error(Shape):
    code: Literal[
        "malformed_json",
        "authentication_failed",
        "not_found",
        "registration_unavailable",
        "payload_too_large",
        "unsupported_media_type",
        "invalid_request",
        "rate_limited",
        "unavailable",
        "server_generation_changed",
        "sequence_reused",
        "sequence_stale",
        "sequence_gap",
    ]


class Health(Shape):
    status: Literal["ok", "unavailable"]

Space = Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{0,47}$")]
Stars = Annotated[int, Field(ge=0, le=3)]


class Attempt(Shape):
    id: Uuid
    help_count: Natural
    completion_help_count: Natural | None = None

    @model_validator(mode="after")
    def check_completion(self):
        if "completion_help_count" in self.model_fields_set and (
            self.completion_help_count is None or self.completion_help_count > self.help_count
        ):
            raise ValueError("invalid completion help count")
        return self


class Performance(Shape):
    ever_solved: bool
    best_stars: Stars

    @model_validator(mode="after")
    def consistent(self):
        if self.ever_solved != (self.best_stars > 0):
            raise ValueError("inconsistent achievement")
        return self


class SpaceSave(Save):
    format: Literal["picross-progress/v2"]
    progress_space: Space
    attempt: Attempt
    performance: Performance

    @model_validator(mode="after")
    def completed_score(self):
        completion = self.completion_help()
        if completion is not None and self.performance.best_stars < max(1, 3 - completion):
            raise ValueError("missing completed attempt score")
        return self

    def completion_help(self):
        if self.attempt.completion_help_count is not None:
            return self.attempt.completion_help_count
        return self.attempt.help_count if self.completed else None


class SpaceRequest(RequestBase):
    format: Literal["picross-sync/v2"]
    progress_space: Space


class SpaceSnapshot(SpaceRequest):
    operation: Literal["snapshot"]
    save: SpaceSave


class SpaceReset(SpaceRequest):
    operation: Literal["reset"]
    definition_revision: Positive


class SpaceChoose(SpaceRequest):
    operation: Literal["resolve", "discard"]
    candidate_id: Uuid


class SpaceRestore(SpaceRequest):
    operation: Literal["restore"]
    history_revision: Positive


SpaceMutationRequest = Annotated[SpaceSnapshot | SpaceReset | SpaceChoose | SpaceRestore, Field(discriminator="operation")]


class Achievement(Shape):
    performance: Performance
    help_count: Natural
    completion_help_count: Natural | None

    @model_validator(mode="after")
    def check_completion(self):
        if self.completion_help_count is not None and (
            self.completion_help_count > self.help_count
            or self.performance.best_stars < max(1, 3 - self.completion_help_count)
        ):
            raise ValueError("invalid effective completion help count")
        return self


class SpaceMutation(Mutation):
    format: Literal["picross-sync/v2"]
    progress_space: Space
    achievement: Achievement | None = None

    @model_validator(mode="after")
    def check_achievement(self):
        if "achievement" in self.model_fields_set and (
            self.achievement is None or self.code not in ("ok", "conflict_saved")
        ):
            raise ValueError("invalid achievement receipt")
        return self


class SpaceCheckpoint(Checkpoint):
    format: Literal["picross-device-checkpoint/v2"]
    progress_space: Space


class SpaceAbandon(Abandon):
    format: Literal["picross-request-abandon/v2"]
    progress_space: Space


class SpaceRecord(Record):
    progress_space: Space
    performance: Performance
    save: SpaceSave | None


class SpaceCandidate(Candidate):
    progress_space: Space
    performance: Performance
    save: SpaceSave | None


class SpacePage(Page[T], Generic[T]):
    progress_space: Space


HelpType = Literal["check", "reveal"]
Uses = dict[Uuid, HelpType]


class TypedAttempt(Shape):
    id: Uuid
    help_count: Natural
    uses: Uses
    completion_uses: Uses | None

    @model_validator(mode="after")
    def consistent(self):
        if self.help_count != len(self.uses):
            raise ValueError("inconsistent help count")
        if self.completion_uses is not None and not self.completion_uses.items() <= self.uses.items():
            raise ValueError("foreign completion use")
        return self


class TypedSave(SpaceSave):
    format: Literal["picross-progress/v3"]
    attempt: TypedAttempt

    def completion_help(self):
        if self.attempt.completion_uses is None:
            if self.completed:
                raise ValueError("missing completion basis")
            return None
        return len(self.attempt.completion_uses)


class TypedSnapshot(SpaceSnapshot):
    format: Literal["picross-sync/v3"]
    save: TypedSave


class TypedReset(SpaceReset):
    format: Literal["picross-sync/v3"]


class TypedChoose(SpaceChoose):
    format: Literal["picross-sync/v3"]


class TypedRestore(SpaceRestore):
    format: Literal["picross-sync/v3"]


TypedMutationRequest = Annotated[TypedSnapshot | TypedReset | TypedChoose | TypedRestore, Field(discriminator="operation")]


class TypedAchievement(TypedAttempt):
    performance: Performance


class TypedMutation(SpaceMutation):
    format: Literal["picross-sync/v3"]
    achievement: TypedAchievement | None = None


class TypedCheckpoint(SpaceCheckpoint):
    format: Literal["picross-device-checkpoint/v3"]


class TypedAbandon(SpaceAbandon):
    format: Literal["picross-request-abandon/v3"]


class TypedRecord(SpaceRecord):
    save: TypedSave | None


class TypedCandidate(SpaceCandidate):
    save: TypedSave | None


class AttemptTime(Shape):
    """Confirmed absolute duration of one attempt on its edit basis. Never a delta."""

    attempt_id: Uuid
    status: Literal["open", "measured", "unknown"]
    started: bool
    incomplete: bool
    start_unix: Natural | None
    active_ms: Natural | None
    end_unix: Natural | None

    @model_validator(mode="after")
    def consistent(self):
        if self.status == "unknown":
            valid = (not self.started and not self.incomplete and self.start_unix is None
                     and self.active_ms is None and self.end_unix is None)
        elif self.active_ms is None or (self.start_unix is None) != (not self.started or self.incomplete):
            valid = False
        elif self.status == "open":
            valid = self.end_unix is None and (self.started or (self.active_ms == 0 and not self.incomplete))
        else:
            valid = self.started and self.end_unix is not None
        if not valid:
            raise ValueError("inconsistent attempt time")
        return self


class Completion(Shape):
    """One booked completion. The service assigns first_solution, checks, reveals and stars."""

    attempt_id: Uuid
    definition_revision: Positive
    first_solution: bool
    incomplete: bool
    start_unix: Natural | None
    active_ms: Natural
    end_unix: Natural
    checks: Natural
    reveals: Natural
    stars: Annotated[int, Field(ge=1, le=3)]

    @model_validator(mode="after")
    def consistent(self):
        if (self.start_unix is None) != self.incomplete or self.checks + self.reveals > MAX_INT \
                or self.stars != max(1, 3 - self.checks - self.reveals):
            raise ValueError("inconsistent completion")
        return self


class TimedSnapshot(TypedSnapshot):
    format: Literal["picross-sync/v4"]
    time: AttemptTime

    @model_validator(mode="after")
    def same_attempt(self):
        if self.time.attempt_id != self.save.attempt.id:
            raise ValueError("time belongs to another attempt")
        if (self.time.status == "open") != (self.save.attempt.completion_uses is None):
            raise ValueError("time status contradicts the completion basis")
        return self


class TimedReset(TypedReset):
    format: Literal["picross-sync/v4"]


class TimedChoose(TypedChoose):
    format: Literal["picross-sync/v4"]


class TimedRestore(TypedRestore):
    format: Literal["picross-sync/v4"]


TimedMutationRequest = Annotated[TimedSnapshot | TimedReset | TimedChoose | TimedRestore, Field(discriminator="operation")]


class TimedAchievement(TypedAchievement):
    time: AttemptTime | None
    completion: Completion | None


class TimedMutation(TypedMutation):
    format: Literal["picross-sync/v4"]
    achievement: TimedAchievement | None = None
    code: Literal[
        "ok",
        "conflict_saved",
        "revision_conflict",
        "candidate_missing",
        "history_missing",
        "conflict_limit",
        "storage_limit",
        "completion_conflict",
        "sequence_reused",
        "sequence_stale",
        "sequence_gap",
        "request_abandoned",
    ]


class TimedCheckpoint(TypedCheckpoint):
    format: Literal["picross-device-checkpoint/v4"]


class TimedAbandon(TypedAbandon):
    format: Literal["picross-request-abandon/v4"]


class TimedRecord(TypedRecord):
    time: AttemptTime | None
    completions: list[Completion]


class TimedCandidate(TypedCandidate):
    time: AttemptTime | None
    completions: list[Completion]
