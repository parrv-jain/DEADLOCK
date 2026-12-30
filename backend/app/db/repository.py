"""Reads and writes recovery sessions, inside a transaction that the caller controls.

Every way to a stored session starts with `create_owner` or `find_owner`, and the second one needs
the key of a browser. There is deliberately no way to list the sessions of everybody.

Writers lock their browser's row first, so two of its requests can neither overlap nor deadlock.
"""

import secrets
from datetime import timedelta
from hashlib import sha256
from itertools import groupby
from typing import Any
from uuid import UUID

from pydantic import TypeAdapter, ValidationError
from sqlalchemy import ColumnElement, Select, delete, func, select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db.models import (
    CaseRevisionRow,
    OwnerRow,
    PlanActionRow,
    PlanOptionRow,
    PlanRow,
    ReplanningEventRow,
    RuleCatalogueRow,
    SessionRow,
)
from app.db.records import (
    ActionSummary,
    CaseRevision,
    OptionSummary,
    PlanSummary,
    RuleBasis,
    SavedEvent,
    SavedPlan,
    SessionHistory,
    SessionInfo,
    SessionSummary,
)
from app.engine.case import DATASET_OF_MODE
from app.engine.compare import PlanChanges
from app.engine.objectives import Objective, Totals
from app.engine.plan_results import Outcome
from app.rules.models import Dataset
from app.rules.snapshot import CatalogueCopy
from app.schemas.case import CaseState, Preferences, ReplanEvent
from app.schemas.extraction import IncidentType
from app.schemas.responses import PlanResponse

# Increase it when stored JSON can no longer be read by the current models, and convert old rows
# in a migration.
FORMAT = 1
EVENT = TypeAdapter(ReplanEvent)
CHANGES = TypeAdapter(PlanChanges)
CATALOGUES = 710_001  # An advisory lock: shared by those who save, alone for who deletes.
NOW = func.clock_timestamp()  # Also moves on while a transaction waits for a lock.
MODE_OF_DATASET = {dataset: mode for mode, dataset in DATASET_OF_MODE.items()}


class OwnerNotFound(Exception):
    """The key is unknown or has expired."""


class SessionNotFound(Exception):
    """No such session, somebody else's, or expired. Callers cannot tell which, on purpose."""


class UnreadableRecord(Exception):
    """Written by another version of the app. Never guess what it meant."""


def create_owner(db: Session, kept_for: timedelta) -> tuple["Owner", str]:
    """A new browser with a new random key. A key that a client brings along is never adopted."""
    access_key = secrets.token_urlsafe(32)  # 256 random bits, so a plain hash protects it.
    row = OwnerRow(key_hash=_hash(access_key), expires_at=NOW + kept_for)
    db.add(row)
    db.flush()
    return Owner(db, row), access_key


def find_owner(db: Session, access_key: str, *, for_update: bool = False) -> "Owner":
    """`for_update` makes other writers of this browser wait until the transaction ends."""
    query = select(OwnerRow).where(
        OwnerRow.key_hash == _hash(access_key), OwnerRow.expires_at > NOW
    )
    row = db.scalar(query.with_for_update() if for_update else query)
    if row is None:
        raise OwnerNotFound("The access key is unknown or has expired")
    return Owner(db, row)


def open_session(
    db: Session, session_id: UUID, access_key: str, *, for_update: bool = False
) -> "OpenSession":
    return find_owner(db, access_key, for_update=for_update).session(session_id)


def delete_expired(db: Session, row: type[SessionRow] | type[OwnerRow], limit: int) -> int:
    """Sessions or browsers whose time is over, at most `limit`. Returns how many."""
    expired = select(row.id).where(row.expires_at <= NOW).limit(limit)
    locked = expired.with_for_update(skip_locked=True)
    return len(db.scalars(delete(row).where(row.id.in_(locked)).returning(row.id)).all())


def delete_unused_catalogues(db: Session, unused_for: timedelta) -> int:
    """Copies of rules that no plan refers to any more. A plan that does keeps its copy."""
    if not db.scalar(select(func.pg_try_advisory_xact_lock(CATALOGUES))):
        return 0  # A plan is being saved right now and may need one. The next run will do.
    used = select(PlanRow.id).where(PlanRow.catalogue_hash == RuleCatalogueRow.hash).exists()
    unused = RuleCatalogueRow.created_at < NOW - unused_for
    query = delete(RuleCatalogueRow).where(unused, ~used).returning(RuleCatalogueRow.hash)
    return len(db.scalars(query).all())


def count_expired(db: Session) -> tuple[int, int]:
    def count(row: type[SessionRow] | type[OwnerRow]) -> int:
        return db.scalars(select(func.count()).where(row.expires_at <= NOW)).one()

    return count(SessionRow), count(OwnerRow)


class Owner:
    """One browser whose key was checked. Every query is limited to its own sessions."""

    def __init__(self, db: Session, row: OwnerRow) -> None:
        self._db = db
        self._row = row

    def session(self, session_id: UUID) -> "OpenSession":
        row = self._db.scalar(self._mine().where(SessionRow.id == session_id))
        if row is None:
            raise SessionNotFound("This browser has no such session")
        return OpenSession(self._db, row)

    def session_of_request(self, request_id: UUID) -> "OpenSession | None":
        row = self._db.scalar(self._mine().where(SessionRow.request_id == request_id))
        return OpenSession(self._db, row) if row else None

    def count(self) -> int:
        """Also counts expired sessions that have not been deleted yet."""
        query = select(func.count()).where(SessionRow.owner_id == self._row.id)
        return self._db.scalars(query).one()

    def create_session(
        self,
        case: CaseState,
        preferences: Preferences,
        kept_for: timedelta,
        *,
        incident: IncidentType | None = None,
        request_id: UUID | None = None,
    ) -> "OpenSession":
        row = SessionRow(
            owner_id=self._row.id,
            request_id=request_id,
            dataset=DATASET_OF_MODE[case.mode].value,
            scenario_id=case.scenario_id,
            incident=incident,
            expires_at=NOW + kept_for,
        )
        self._db.add(row)
        self._row.expires_at = NOW + kept_for
        self._db.flush()
        opened = OpenSession(self._db, row)
        opened.add_revision(case, preferences)
        return opened

    def sessions(self) -> tuple[SessionSummary, ...]:
        """Most recently changed first."""
        rows = self._db.scalars(self._mine().order_by(SessionRow.updated_at.desc(), SessionRow.id))
        opened = [OpenSession(self._db, row) for row in rows]
        newest = select(PlanRow.session_id, func.max(PlanRow.version)).group_by(PlanRow.session_id)
        mine = PlanRow.session_id.in_([session.id for session in opened])
        plans = _plan_summaries(
            self._db, mine, tuple_(PlanRow.session_id, PlanRow.version).in_(newest.where(mine))
        )
        return tuple(
            SessionSummary(
                session=session.info(),
                revision=session.current_revision(),
                plan=next(iter(plans.get(session.id, ())), None),
            )
            for session in opened
        )

    def renew(self, session: "OpenSession | None", kept_for: timedelta) -> None:
        """Counts as use: the time until deletion starts again."""
        self._row.expires_at = NOW + kept_for
        self._db.flush()
        if session is not None:
            session.renew(kept_for)

    def needs_renewal(self, kept_for: timedelta) -> bool:
        return _is_running_out(self._db, OwnerRow.expires_at, OwnerRow.id == self._row.id, kept_for)

    def delete_if_unused(self) -> bool:
        """The key opens nothing any more once the last session is gone."""
        if self.count():
            return False
        self._db.delete(self._row)
        self._db.flush()
        return True

    def _mine(self) -> Select[tuple[SessionRow]]:
        return select(SessionRow).where(
            SessionRow.owner_id == self._row.id, SessionRow.expires_at > NOW
        )


class OpenSession:
    """One session of a browser whose key was checked. Every query is limited to it."""

    def __init__(self, db: Session, row: SessionRow) -> None:
        self._db = db
        self._row = row
        self._id = row.id

    @property
    def id(self) -> UUID:
        return self._id

    def info(self) -> SessionInfo:
        self._db.refresh(self._row)
        return SessionInfo(
            id=self._id,
            mode=MODE_OF_DATASET[Dataset(self._row.dataset)],
            scenario_id=self._row.scenario_id,
            incident=IncidentType(self._row.incident) if self._row.incident else None,
            created_at=self._row.created_at,
            updated_at=self._row.updated_at,
            expires_at=self._row.expires_at,
        )

    def renew(self, kept_for: timedelta) -> None:
        self._row.last_active_at = NOW
        self._row.expires_at = NOW + kept_for
        self._db.flush()

    def needs_renewal(self, kept_for: timedelta) -> bool:
        """At most once an hour, so that reading does not always write."""
        return _is_running_out(self._db, SessionRow.expires_at, SessionRow.id == self._id, kept_for)

    def set_incident(self, incident: IncidentType | None) -> None:
        self._row.incident = incident

    # The case

    def revision(self, number: int) -> CaseRevision:
        query = select(CaseRevisionRow).where(CaseRevisionRow.session_id == self._id)
        return _revision(self._db.scalars(query.where(CaseRevisionRow.number == number)).one())

    def newest_revision(self) -> int:
        number = func.coalesce(func.max(CaseRevisionRow.number), 0)
        return self._db.scalars(select(number).where(CaseRevisionRow.session_id == self._id)).one()

    def current_revision(self) -> CaseRevision:
        query = select(CaseRevisionRow).where(CaseRevisionRow.session_id == self._id)
        row = self._db.scalars(query.order_by(CaseRevisionRow.number.desc()).limit(1)).one()
        return _revision(row)

    def add_revision(self, case: CaseState, preferences: Preferences) -> CaseRevision:
        row = CaseRevisionRow(
            session_id=self._id,
            number=self.newest_revision() + 1,
            format=FORMAT,
            case_state=case.model_dump(mode="json"),
            preferences=preferences.model_dump(mode="json"),
        )
        self._add(row)
        return _revision(row)

    # Plans

    def newest_version(self) -> int:
        """0 if there is no plan yet."""
        version = func.coalesce(func.max(PlanRow.version), 0)
        return self._db.scalars(select(version).where(PlanRow.session_id == self._id)).one()

    def plan(self, version: int | None = None) -> SavedPlan | None:
        """The newest plan, unless a version is given."""
        query = (
            select(PlanRow, CaseRevisionRow)
            .join(
                CaseRevisionRow,
                (CaseRevisionRow.session_id == PlanRow.session_id)
                & (CaseRevisionRow.number == PlanRow.case_revision),
            )
            .where(PlanRow.session_id == self._id)
            .order_by(PlanRow.version.desc())
            .limit(1)
        )
        if version is not None:
            query = query.where(PlanRow.version == version)
        found = self._db.execute(query).one_or_none()
        return _plan(*found) if found else None

    def add_plan(
        self, response: PlanResponse, revision: int, catalogue: CatalogueCopy, max_age_days: int
    ) -> SavedPlan:
        """The plan with its alternatives. The case is not repeated: it is in the revision."""
        # Leaves out what a ReplanResponse has in addition. That belongs to the event.
        response = PlanResponse(
            **{name: getattr(response, name) for name in PlanResponse.model_fields}
        )
        self._keep_catalogue(catalogue)
        row = PlanRow(
            session_id=self._id,
            version=self.newest_version() + 1,
            case_revision=revision,
            dataset=response.result.dataset.value,
            catalogue_hash=catalogue.hash,
            as_of=response.result.as_of,
            rule_max_age_days=max_age_days,
            outcome=response.result.outcome.value,
            format=FORMAT,
            snapshot=response.model_dump(mode="json", exclude={"case", "preferences"}),
        )
        self._add(row)
        self._add_options(row.id, response)
        return SavedPlan(
            id=row.id,
            version=row.version,
            case_revision=revision,
            basis=_basis(row),
            response=response,
            created_at=row.created_at,
        )

    def used_rules(self, plan: SavedPlan) -> dict[str, Any]:
        """The rules as they were when this plan was made. For comparison, never for planning."""
        rules = RuleCatalogueRow.content["rules"]
        query = select(rules).where(RuleCatalogueRow.hash == plan.basis.catalogue_hash)
        return self._db.scalars(query).one()

    # Events

    def event_of_request(self, request_id: UUID) -> SavedEvent | None:
        row = self._db.scalar(
            select(ReplanningEventRow).where(
                ReplanningEventRow.session_id == self._id,
                ReplanningEventRow.request_id == request_id,
            )
        )
        return _event(row) if row else None

    def add_event(
        self,
        event: ReplanEvent,
        changes: PlanChanges,
        before: int,
        after: int,
        request_id: UUID | None = None,
    ) -> SavedEvent:
        row = ReplanningEventRow(
            session_id=self._id,
            previous_version=before,
            resulting_version=after,
            request_id=request_id,
            event_type=event.type,
            format=FORMAT,
            event=EVENT.dump_python(event, mode="json"),
            changes=CHANGES.dump_python(changes, mode="json"),
        )
        self._add(row)
        return _event(row)

    # Everything

    def history(self) -> SessionHistory:
        revisions = self._db.scalars(
            select(CaseRevisionRow)
            .where(CaseRevisionRow.session_id == self._id)
            .order_by(CaseRevisionRow.number)
        )
        events = self._db.scalars(
            select(ReplanningEventRow)
            .where(ReplanningEventRow.session_id == self._id)
            .order_by(ReplanningEventRow.resulting_version)
        )
        return SessionHistory(
            session=self.info(),
            revisions=tuple(_revision(row) for row in revisions),
            plans=_plan_summaries(self._db, PlanRow.session_id == self._id).get(self._id, ()),
            events=tuple(_event(row) for row in events),
        )

    def delete(self) -> None:
        """Removes this session with everything that belongs to it. Copies of rules stay."""
        self._db.delete(self._row)
        self._db.flush()

    # Details

    def _add(self, row: CaseRevisionRow | PlanRow | ReplanningEventRow) -> None:
        self._db.add(row)
        self._row.updated_at = NOW
        self._db.flush()

    def _keep_catalogue(self, catalogue: CatalogueCopy) -> None:
        """The hash is the key, so equal rules are stored once and never changed."""
        self._db.execute(select(func.pg_advisory_xact_lock_shared(CATALOGUES)))
        self._db.execute(
            insert(RuleCatalogueRow)
            .values(hash=catalogue.hash, dataset=catalogue.dataset.value, content=catalogue.content)
            .on_conflict_do_nothing(index_elements=[RuleCatalogueRow.hash])
        )

    def _add_options(self, plan_id: UUID, response: PlanResponse) -> None:
        result = response.result
        options = [plan for plan in (result.plan, *result.alternatives) if plan is not None]
        self._db.add_all(
            PlanOptionRow(
                plan_id=plan_id,
                rank=rank,
                objective=plan.objective.value,
                is_complete=plan.is_complete,
                elapsed_days=plan.totals.elapsed_days,
                cost_paise=plan.totals.cost_paise,
                visits=plan.totals.visits,
            )
            for rank, plan in enumerate(options)
        )
        self._db.flush()
        self._db.add_all(
            PlanActionRow(
                plan_id=plan_id,
                rank=rank,
                number=step.number,
                route_id=step.route,
                item_id=step.obtains,
                start_day=step.start_day,
                order_in_day=step.order_in_day,
                duration_days=step.duration_days,
            )
            for rank, plan in enumerate(options)
            for step in plan.steps
        )
        self._db.flush()


def _plan_summaries(
    db: Session, *conditions: ColumnElement[bool]
) -> dict[UUID, tuple[PlanSummary, ...]]:
    """By session, oldest first. Without the snapshots, which are large."""
    result = PlanRow.snapshot["result"]
    plans = db.execute(
        select(
            PlanRow.id,
            PlanRow.session_id,
            PlanRow.version,
            PlanRow.case_revision,
            PlanRow.catalogue_hash,
            PlanRow.as_of,
            PlanRow.rule_max_age_days,
            PlanRow.outcome,
            PlanRow.created_at,
            result["headline"].label("headline"),
            result["goals_blocked"].label("goals_blocked"),
            result["plan"]["goals"].label("goals_planned"),
            result["plan"]["open_ended"].label("open_ended"),
        )
        .where(*conditions)
        .order_by(PlanRow.session_id, PlanRow.version)
    ).all()
    ids = [plan.id for plan in plans]
    options = db.scalars(
        select(PlanOptionRow)
        .where(PlanOptionRow.plan_id.in_(ids))
        .order_by(PlanOptionRow.plan_id, PlanOptionRow.rank)
    ).all()
    rows = db.scalars(
        select(PlanActionRow)
        .where(PlanActionRow.plan_id.in_(ids))
        .order_by(PlanActionRow.plan_id, PlanActionRow.rank, PlanActionRow.number)
    )
    actions = {
        key: tuple(_action(row) for row in group)
        for key, group in groupby(rows, key=lambda row: (row.plan_id, row.rank))
    }
    options_of = {
        plan_id: tuple(
            OptionSummary(
                objective=Objective(option.objective),
                is_complete=option.is_complete,
                totals=Totals(option.elapsed_days, option.cost_paise, option.visits),
                actions=actions.get((plan_id, option.rank), ()),
            )
            for option in group
        )
        for plan_id, group in groupby(options, key=lambda option: option.plan_id)
    }
    return {
        session_id: tuple(
            PlanSummary(
                id=plan.id,
                version=plan.version,
                case_revision=plan.case_revision,
                basis=_basis(plan),
                outcome=Outcome(plan.outcome),
                headline=plan.headline,
                goals_planned=tuple(plan.goals_planned or ()),
                goals_blocked=tuple(plan.goals_blocked),
                open_ended=tuple(plan.open_ended or ()),
                options=options_of.get(plan.id, ()),
                created_at=plan.created_at,
            )
            for plan in group
        )
        for session_id, group in groupby(plans, key=lambda plan: plan.session_id)
    }


def _is_running_out(
    db: Session, expires_at: Any, of: ColumnElement[bool], kept_for: timedelta
) -> bool:
    return db.scalars(select(expires_at < NOW + kept_for - timedelta(hours=1)).where(of)).one()


def _hash(access_key: str) -> bytes:
    return sha256(access_key.encode()).digest()


def _checked[T](stored_format: int, adapter: TypeAdapter[T], value: Any) -> T:
    if stored_format != FORMAT:
        raise UnreadableRecord(f"The record has format {stored_format}, not {FORMAT}")
    try:
        return adapter.validate_python(value)
    except ValidationError:
        raise UnreadableRecord("The record does not fit the current models") from None


def _revision(row: CaseRevisionRow) -> CaseRevision:
    return CaseRevision(
        number=row.number,
        case=_checked(row.format, TypeAdapter(CaseState), row.case_state),
        preferences=_checked(row.format, TypeAdapter(Preferences), row.preferences),
        created_at=row.created_at,
    )


def _plan(row: PlanRow, revision: CaseRevisionRow) -> SavedPlan:
    whole = row.snapshot | {"case": revision.case_state, "preferences": revision.preferences}
    return SavedPlan(
        id=row.id,
        version=row.version,
        case_revision=row.case_revision,
        basis=_basis(row),
        response=_checked(row.format, TypeAdapter(PlanResponse), whole),
        created_at=row.created_at,
    )


def _event(row: ReplanningEventRow) -> SavedEvent:
    return SavedEvent(
        previous_version=row.previous_version,
        resulting_version=row.resulting_version,
        event=_checked(row.format, EVENT, row.event),
        changes=_checked(row.format, CHANGES, row.changes),
        created_at=row.created_at,
    )


def _basis(row: Any) -> RuleBasis:  # A PlanRow, or a result row with the same columns.
    return RuleBasis(row.catalogue_hash, row.as_of, row.rule_max_age_days)


def _action(row: PlanActionRow) -> ActionSummary:
    return ActionSummary(
        route=row.route_id,
        obtains=row.item_id,
        start_day=row.start_day,
        order_in_day=row.order_in_day,
        duration_days=row.duration_days,
    )
