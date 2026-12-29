"""Reads and writes recovery sessions, inside a transaction that the caller controls.

The only ways to a stored session are `create` and `open_session`, and the second one needs the
access key. There is deliberately no way to list sessions.
"""

import hmac
import secrets
from hashlib import sha256
from itertools import groupby
from typing import Any
from uuid import UUID

from pydantic import TypeAdapter, ValidationError
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db.models import (
    CaseRevisionRow,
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
    NewSession,
    OptionSummary,
    PlanSummary,
    RuleBasis,
    SavedEvent,
    SavedPlan,
    SessionHistory,
    SessionInfo,
)
from app.engine.case import DATASET_OF_MODE
from app.engine.compare import PlanChanges
from app.engine.objectives import Objective, Totals
from app.engine.plan_results import Outcome
from app.rules.models import Dataset
from app.rules.snapshot import CatalogueCopy
from app.schemas.case import CaseState, Preferences, ReplanEvent
from app.schemas.responses import PlanResponse

# Increase it when stored JSON can no longer be read by the current models, and convert old rows
# in a migration.
FORMAT = 1
EVENT = TypeAdapter(ReplanEvent)
CHANGES = TypeAdapter(PlanChanges)
MODE_OF_DATASET = {dataset: mode for mode, dataset in DATASET_OF_MODE.items()}


class SessionNotFound(Exception):
    """No such session, or the wrong key. Callers cannot tell which, on purpose."""


class UnreadableRecord(Exception):
    """Written by another version of the app. Never guess what it meant."""


def create_session(
    db: Session, case: CaseState, preferences: Preferences
) -> tuple["OpenSession", NewSession]:
    access_key = secrets.token_urlsafe(32)  # 256 random bits, so a plain hash protects it.
    row = SessionRow(
        access_key_hash=_hash(access_key),
        dataset=DATASET_OF_MODE[case.mode].value,
        scenario_id=case.scenario_id,
    )
    db.add(row)
    db.flush()
    opened = OpenSession(db, row)
    opened.add_revision(case, preferences)
    return opened, NewSession(opened.info(), access_key)


def open_session(
    db: Session, session_id: UUID, access_key: str, *, for_update: bool = False
) -> "OpenSession":
    """`for_update` makes other writers of this session wait until the transaction ends."""
    query = select(SessionRow).where(SessionRow.id == session_id)
    row = db.scalar(query.with_for_update() if for_update else query)
    if row is None or not hmac.compare_digest(row.access_key_hash, _hash(access_key)):
        raise SessionNotFound("There is no such session for this key")
    return OpenSession(db, row)


class OpenSession:
    """One session whose key was checked. Every query is limited to it."""

    def __init__(self, db: Session, row: SessionRow) -> None:
        self._db = db
        self._row = row
        self._id = row.id

    def info(self) -> SessionInfo:
        self._db.refresh(self._row)
        return SessionInfo(
            id=self._id,
            mode=MODE_OF_DATASET[Dataset(self._row.dataset)],
            scenario_id=self._row.scenario_id,
            created_at=self._row.created_at,
            updated_at=self._row.updated_at,
        )

    # The case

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

    def add_event(
        self, event: ReplanEvent, changes: PlanChanges, before: int, after: int
    ) -> SavedEvent:
        row = ReplanningEventRow(
            session_id=self._id,
            previous_version=before,
            resulting_version=after,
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
            plans=self._plan_summaries(),
            events=tuple(_event(row) for row in events),
        )

    def delete(self) -> None:
        """Removes this session with everything that belongs to it. Copies of rules stay."""
        self._db.delete(self._row)
        self._db.flush()

    # Details

    def _add(self, row: CaseRevisionRow | PlanRow | ReplanningEventRow) -> None:
        self._db.add(row)
        self._row.updated_at = func.clock_timestamp()
        self._db.flush()

    def _keep_catalogue(self, catalogue: CatalogueCopy) -> None:
        """The hash is the key, so equal rules are stored once and never changed."""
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

    def _plan_summaries(self) -> tuple[PlanSummary, ...]:
        """Without the snapshots, which are large."""
        columns = (
            PlanRow.id,
            PlanRow.version,
            PlanRow.case_revision,
            PlanRow.catalogue_hash,
            PlanRow.as_of,
            PlanRow.rule_max_age_days,
            PlanRow.outcome,
            PlanRow.created_at,
        )
        plans = self._db.execute(
            select(*columns).where(PlanRow.session_id == self._id).order_by(PlanRow.version)
        ).all()
        options = self._db.scalars(
            select(PlanOptionRow)
            .join(PlanRow, PlanRow.id == PlanOptionRow.plan_id)
            .where(PlanRow.session_id == self._id)
            .order_by(PlanOptionRow.plan_id, PlanOptionRow.rank)
        ).all()
        rows = self._db.scalars(
            select(PlanActionRow)
            .join(PlanRow, PlanRow.id == PlanActionRow.plan_id)
            .where(PlanRow.session_id == self._id)
            .order_by(PlanActionRow.plan_id, PlanActionRow.rank, PlanActionRow.number)
        )
        actions = {
            key: tuple(_action(row) for row in group)
            for key, group in groupby(rows, key=lambda row: (row.plan_id, row.rank))
        }
        return tuple(
            PlanSummary(
                id=plan.id,
                version=plan.version,
                case_revision=plan.case_revision,
                basis=_basis(plan),
                outcome=Outcome(plan.outcome),
                options=tuple(
                    OptionSummary(
                        objective=Objective(option.objective),
                        is_complete=option.is_complete,
                        totals=Totals(option.elapsed_days, option.cost_paise, option.visits),
                        actions=actions.get((plan.id, option.rank), ()),
                    )
                    for option in options
                    if option.plan_id == plan.id
                ),
                created_at=plan.created_at,
            )
            for plan in plans
        )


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
