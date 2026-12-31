"""Saved sessions, against a real PostgreSQL. All cases are fictional."""

import logging
import traceback
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

import pytest
from approved import ApprovedCatalogue
from sqlalchemy import Engine, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.base import Base
from app.db.models import PlanActionRow, PlanOptionRow, PlanRow, RuleCatalogueRow, SessionRow
from app.db.repository import OpenSession, OwnerNotFound, SessionNotFound, UnreadableRecord
from app.db.session import Database, DatabaseError, DatabaseUnavailable, build_engine
from app.engine.case import Mode
from app.engine.plan_results import Outcome
from app.schemas.case import (
    CaseState,
    FactCorrected,
    ItemFound,
    ItemRecovered,
    PlanRequest,
    Preferences,
    PreferencesChanged,
    RouteRefused,
)
from app.services import recovery_sessions
from app.services.catalogue import LoadedRules, RuleCatalogue, get_catalogue
from app.services.errors import InvalidCase, UnknownScenario
from app.services.planning import plan_case
from app.services.recovery_sessions import (
    PlanNotFound,
    PlanOutdated,
    RecoverySessions,
    SessionChanged,
    UnverifiedPlan,
)

pytestmark = pytest.mark.db
REFUSAL = RouteRefused(type="route_refused", route="birth_record_express")
FASTEST = Preferences()
LATE = datetime(2100, 1, 1, tzinfo=UTC)
type Owner = tuple  # Session ID and access key.


@pytest.fixture
def sessions(database: Database) -> RecoverySessions:
    return RecoverySessions(database, get_catalogue())


def start(sessions: RecoverySessions, scenario: str = "flood") -> Owner:
    created = sessions.create(get_catalogue().scenario(scenario).case(), FASTEST)
    return created.session.id, created.access_key


def count(engine: Engine, table: str) -> int:
    with engine.connect() as connection:
        return connection.scalar(select(func.count()).select_from(Base.metadata.tables[table]))


def stored_text(engine: Engine) -> str:
    """Everything in every table."""
    with engine.connect() as connection:
        return " ".join(
            str(tuple(row))
            for table in Base.metadata.sorted_tables
            for row in connection.execute(text(f"SELECT t::text FROM {table.name} t"))
        )


# The whole path


def test_plan_event_revised_plan_and_history(sessions: RecoverySessions, engine: Engine):
    owner = start(sessions)
    first = sessions.make_plan(*owner)
    event, second = sessions.record_event(*owner, REFUSAL, based_on=1)

    assert (first.version, second.version) == (1, 2)
    assert first.response.result.plan.totals.elapsed_days == 32
    assert second.response.result.plan.totals.elapsed_days == 45
    assert (event.previous_version, event.resulting_version, event.event) == (1, 2, REFUSAL)

    history = sessions.history(*owner)
    assert [r.case.refused_routes for r in history.revisions] == [[], ["birth_record_express"]]
    assert [(p.version, p.case_revision, p.outcome) for p in history.plans] == [
        (1, 1, "complete"),
        (2, 2, "complete"),
    ]
    assert history.events == (event,)

    current = sessions.load(*owner)
    assert (current.revision.number, current.plan.plan, current.plan.check.is_current) == (
        2,
        second,
        True,
    )
    original = sessions.plan(*owner, 1)
    assert original.plan == first
    assert not original.check.is_current  # It was made for the case before the refusal.


def test_everything_survives_new_connections(sessions: RecoverySessions, engine: Engine):
    owner = start(sessions)
    first = sessions.make_plan(*owner)
    sessions.record_event(*owner, REFUSAL, based_on=1)
    before = sessions.history(*owner)

    # What a restart of PostgreSQL does to open connections. The pool must replace them.
    with engine.connect() as connection:
        connection.execute(
            text(
                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                "WHERE datname = current_database() AND pid <> pg_backend_pid()"
            )
        )
    assert sessions.history(*owner) == before

    # What a restart of the backend does: a new pool and nothing in memory.
    engine.dispose()
    fresh = RecoverySessions(Database(engine), RuleCatalogue())
    assert fresh.history(*owner) == before
    assert fresh.plan(*owner, 1).plan == first


@pytest.mark.parametrize("scenario", [entry.id for entry in get_catalogue().scenarios()])
def test_every_demonstration_is_stored_exactly(sessions: RecoverySessions, scenario: str):
    owner = start(sessions, scenario)
    saved = sessions.make_plan(*owner)
    loaded = sessions.plan(*owner, 1)
    assert loaded.plan == saved
    assert loaded.check == recovery_sessions.PlanCheck()
    assert loaded.check.is_current

    result = saved.response.result
    plans = [plan for plan in (result.plan, *result.alternatives) if plan]
    (summary,) = sessions.history(*owner).plans
    assert [option.totals for option in summary.options] == [plan.totals for plan in plans]
    for option, plan in zip(summary.options, plans, strict=True):
        assert [
            (a.route, a.obtains, a.start_day, a.order_in_day, a.duration_days)
            for a in option.actions
        ] == [
            (s.route, s.obtains, s.start_day, s.order_in_day, s.duration_days) for s in plan.steps
        ]


def test_same_day_order_and_immediate_results(sessions: RecoverySessions):
    owner = start(sessions, "same_day")
    sessions.make_plan(*owner)
    recommended = sessions.history(*owner).plans[0].options[0]
    first_day = [a for a in recommended.actions if a.start_day == 0]
    assert [a.order_in_day for a in first_day] == [1, 2, 3, 3, 4]  # Two are independent.
    assert 0 in {a.duration_days for a in first_day}
    # The route's own words are in the snapshot: at once because a source says so.
    steps = sessions.plan(*owner, 1).plan.response.result.plan.steps
    assert all(step.is_immediate == (step.duration_days == 0) for step in steps)


def test_a_chain_of_events_keeps_every_step(sessions: RecoverySessions):
    owner = start(sessions)
    sessions.make_plan(*owner)
    events = [
        ItemRecovered(
            type="item_recovered",
            item="EX_BIRTH_RECORD",
            route="birth_record_express",
            paid_paise=60_000,
        ),
        RouteRefused(type="route_refused", route="citizen_card_interview"),
        ItemFound(type="item_found", item="EX_NEIGHBOUR_STATEMENT"),
        PreferencesChanged(
            type="preferences_changed", preferences=Preferences(objective="cheapest")
        ),
    ]
    for version, event in enumerate(events, start=1):
        sessions.record_event(*owner, event, based_on=version)

    history = sessions.history(*owner)
    assert [entry.event for entry in history.events] == events
    assert [plan.version for plan in history.plans] == [1, 2, 3, 4, 5]
    final = history.revisions[-1]
    assert final.preferences.objective == "cheapest"
    assert [entry.paid_paise for entry in final.case.history] == [60_000, None]
    assert sessions.load(*owner).plan.plan.response.history.paid_paise == 60_000


def test_corrected_answers_are_stored(sessions: RecoverySessions):
    owner = start(sessions, "eligibility")
    fact = next(iter(get_catalogue().load(Mode.DEMO, "eligibility").rule_set.rules.values()))
    fact_id = fact.eligibility[0].fact
    sessions.make_plan(*owner)
    known = get_catalogue().load(Mode.DEMO, "eligibility").rule_set.items[fact_id]
    value = 40 if known.answer == "number" else True
    sessions.record_event(
        *owner, FactCorrected(type="fact_corrected", fact=fact_id, value=value), based_on=1
    )
    assert sessions.load(*owner).revision.case.facts[fact_id] == value


# Editing the case


def test_updating_the_case_adds_a_revision_and_outdates_the_plan(sessions: RecoverySessions):
    owner = start(sessions)
    sessions.make_plan(*owner)
    case = sessions.load(*owner).revision.case
    changed = case.model_copy(update={"held": sorted([*case.held, "EX_NEIGHBOUR_STATEMENT"])})

    assert sessions.update_case(*owner, changed, FASTEST, based_on=1).number == 2
    assert not sessions.load(*owner).plan.check.is_current
    with pytest.raises(PlanOutdated):
        sessions.record_event(*owner, REFUSAL, based_on=1)
    assert sessions.make_plan(*owner).case_revision == 2


def test_an_edit_based_on_an_old_case_is_refused(sessions: RecoverySessions):
    owner = start(sessions)
    case = sessions.load(*owner).revision.case
    sessions.update_case(*owner, case, Preferences(objective="cheapest"), based_on=1)
    with pytest.raises(SessionChanged):
        sessions.update_case(*owner, case, FASTEST, based_on=1)
    assert sessions.load(*owner).revision.preferences.objective == "cheapest"


def test_an_edit_cannot_switch_rules_or_rewrite_finished_work(sessions: RecoverySessions):
    owner = start(sessions)
    sessions.make_plan(*owner)
    sessions.record_event(*owner, REFUSAL, based_on=1)
    case = sessions.load(*owner).revision.case
    other = get_catalogue().scenario("deadlock").case()
    real = get_catalogue().examples()[0].case()
    for replacement in (other, real, case.model_copy(update={"history": []})):
        with pytest.raises(InvalidCase):
            sessions.update_case(*owner, replacement, FASTEST, based_on=2)
    assert sessions.load(*owner).revision.number == 2


def test_planning_twice_saves_one_plan(sessions: RecoverySessions, engine: Engine):
    owner = start(sessions)
    assert sessions.make_plan(*owner) == sessions.make_plan(*owner)
    assert count(engine, "plans") == 1


# Invalid data


@pytest.mark.parametrize(
    "changes",
    [
        {"held": ["ABCDE1234F"]},  # Shaped like a PAN, so also like an ID of ours.
        {"goals": ["NOT_A_DOCUMENT"]},
        {"facts": {"NOT_A_QUESTION": True}},
        {"refused_routes": ["no_such_route"]},
    ],
)
def test_unknown_ids_are_never_stored(sessions: RecoverySessions, engine: Engine, changes: dict):
    case = CaseState.model_validate({"mode": "demo", "scenario_id": "flood"} | changes)
    with pytest.raises(InvalidCase):
        sessions.create(case, FASTEST)
    owner = start(sessions)
    with pytest.raises(InvalidCase):
        sessions.update_case(*owner, case, FASTEST, based_on=1)
    assert count(engine, "case_revisions") == 1


def test_an_impossible_event_leaves_no_trace(sessions: RecoverySessions, engine: Engine):
    owner = start(sessions)
    sessions.make_plan(*owner)
    with pytest.raises(InvalidCase):
        sessions.record_event(
            *owner, RouteRefused(type="route_refused", route="no_such_route"), based_on=1
        )
    assert (count(engine, "case_revisions"), count(engine, "plans")) == (1, 1)
    assert count(engine, "replanning_events") == 0


def test_an_event_needs_a_plan(sessions: RecoverySessions):
    with pytest.raises(PlanOutdated):
        sessions.record_event(*start(sessions), REFUSAL, based_on=1)


# Ownership


def test_only_the_key_of_a_session_opens_it(sessions: RecoverySessions, engine: Engine):
    mine, other = start(sessions), start(sessions, "deadlock")
    case = sessions.load(*mine).revision.case
    actions: list[Callable[..., object]] = [
        sessions.load,
        sessions.make_plan,
        sessions.history,
        sessions.delete,
        lambda *owner: sessions.plan(*owner, 1),
        lambda *owner: sessions.update_case(*owner, case, FASTEST, based_on=1),
        lambda *owner: sessions.record_event(*owner, REFUSAL, based_on=1),
    ]
    messages = set()
    for action in actions:
        for stranger in ((mine[0], other[1]), (uuid4(), other[1]), (uuid4(), mine[1])):
            with pytest.raises(SessionNotFound) as error:
                action(*stranger)
            messages.add(str(error.value))
        for session_id in (mine[0], uuid4()):
            with pytest.raises(OwnerNotFound):
                action(session_id, "not a key")
    assert len(messages) == 1  # A stranger cannot tell whether the session exists.
    assert count(engine, "recovery_sessions") == 2
    assert count(engine, "case_revisions") == 2


def test_the_key_itself_is_not_stored_or_printed(sessions: RecoverySessions, engine: Engine):
    created = sessions.create(get_catalogue().scenario("flood").case(), FASTEST)
    assert len(created.access_key) >= 43
    assert created.access_key not in repr(created)
    assert created.access_key not in stored_text(engine)
    assert created.access_key.encode().hex() not in stored_text(engine)


# Deleting


def test_deleting_removes_one_session_and_no_rules(sessions: RecoverySessions, engine: Engine):
    mine, other = start(sessions), start(sessions)
    for owner in (mine, other):
        sessions.make_plan(*owner)
        sessions.record_event(*owner, REFUSAL, based_on=1)
    kept = sessions.history(*other)

    sessions.delete(*mine)

    with pytest.raises(OwnerNotFound):  # It was the last one, so its key is gone as well.
        sessions.load(*mine)
    assert sessions.history(*other) == kept
    assert str(mine[0]) not in stored_text(engine)
    with Session(engine) as db:
        assert db.scalar(select(func.count(func.distinct(PlanOptionRow.plan_id)))) == 2
        assert db.scalar(select(func.count(func.distinct(PlanActionRow.plan_id)))) == 2
    assert count(engine, "rule_catalogues") == 1


# Rules


class ChangedCatalogue(RuleCatalogue):
    """The same rules with one difference, or judged on another day."""

    def __init__(self, change: Callable[[LoadedRules], LoadedRules]) -> None:
        super().__init__()
        self._change = change

    def load(self, mode: Mode, scenario_id: str | None) -> LoadedRules:
        return self._change(super().load(mode, scenario_id))


def with_new_fee(loaded: LoadedRules) -> LoadedRules:
    rules = dict(loaded.rule_set.rules)
    rule = rules["birth_record_express"]
    fee = rule.fee.model_copy(update={"paise": rule.fee.paise + 100})
    rules[rule.id] = rule.model_copy(update={"fee": fee})
    return replace(loaded, rule_set=replace(loaded.rule_set, rules=rules))


def test_equal_rules_are_stored_once_and_others_apart(sessions: RecoverySessions, engine: Engine):
    hashes = [
        sessions.make_plan(*start(sessions, name)).basis.catalogue_hash
        for name in ("flood", "flood", "deadlock")
    ]
    assert hashes[0] == hashes[1] != hashes[2]
    with Session(engine) as db:
        stored = {row.hash: row for row in db.scalars(select(RuleCatalogueRow))}
    assert set(stored) == set(hashes)
    source = stored[hashes[0]].content["rules"]["birth_record_express"]["sources"][0]
    assert {"url", "title", "checked_on", "accessed_on"} <= source.keys()


def test_a_changed_rule_outdates_a_plan_but_not_its_history(
    sessions: RecoverySessions, database: Database, engine: Engine
):
    owner = start(sessions)
    first = sessions.make_plan(*owner)
    later = RecoverySessions(database, ChangedCatalogue(with_new_fee))

    loaded = later.plan(*owner, 1)
    assert loaded.plan == first
    assert not loaded.check.is_current
    assert loaded.check.changed_routes == ("birth_record_express",)
    assert loaded.check.unusable_routes == ()
    with pytest.raises(PlanOutdated):
        later.record_event(*owner, REFUSAL, based_on=1)

    second = later.make_plan(*owner)
    assert (second.version, second.case_revision) == (2, 1)
    assert second.basis.catalogue_hash != first.basis.catalogue_hash
    assert count(engine, "rule_catalogues") == 2
    assert sessions.plan(*owner, 1).plan == first


def test_a_verification_that_expires_outdates_a_plan(
    sessions: RecoverySessions, database: Database
):
    owner = start(sessions)
    plan = sessions.make_plan(*owner)

    def in_a_year(loaded: LoadedRules) -> LoadedRules:
        return replace(loaded, today=loaded.today + timedelta(days=365))

    later = RecoverySessions(database, ChangedCatalogue(in_a_year))
    check = later.plan(*owner, 1).check
    assert not check.is_current
    assert check.changed_routes == ()  # The rules are the same. Only their checks are too old.
    steps = {step.route for step in plan.response.result.plan.steps}
    assert steps <= set(check.unusable_routes)
    assert later.make_plan(*owner).response.result.outcome is Outcome.BLOCKED


def test_history_outlives_a_removed_demonstration(sessions: RecoverySessions, database: Database):
    owner = start(sessions)
    first = sessions.make_plan(*owner)

    def removed(_: LoadedRules) -> LoadedRules:
        raise UnknownScenario("gone")

    later = RecoverySessions(database, ChangedCatalogue(removed))
    assert later.plan(*owner, 1).plan == first
    assert not later.load(*owner).plan.check.is_current


# The real rules that the project owner has approved, as in test_real_rules.py.
VERIFIED = {"aadhaar_download", "aadhaar_order_pvc_card"}


@pytest.mark.parametrize("example", get_catalogue().examples(), ids=lambda example: example.id)
def test_saved_real_cases_are_planned_with_verified_rules_only(sessions: RecoverySessions, example):
    created = sessions.create(example.case(), example.preferences())
    owner = (created.session.id, created.access_key)
    saved = sessions.make_plan(*owner)
    assert (created.session.mode, created.session.scenario_id) == (Mode.VERIFIED, None)
    result = saved.response.result
    if example.id == "fire_with_scans":  # The only one that has what the approved rules need.
        assert result.outcome is Outcome.PARTIAL
        assert {step.route for step in result.plan.steps} == VERIFIED
    else:
        assert (result.outcome, result.plan) == (Outcome.BLOCKED, None)
        assert sessions.history(*owner).plans[0].options == ()
    assert sessions.plan(*owner, 1).plan == saved


def test_a_plan_with_unverified_rules_is_never_saved(
    sessions: RecoverySessions, engine: Engine, monkeypatch: pytest.MonkeyPatch
):
    """TEST ONLY: `ApprovedCatalogue` pretends that rules were approved."""
    example = next(e for e in get_catalogue().examples() if e.id == "flood_phone_only")
    request = PlanRequest(case=example.case(), preferences=example.preferences())
    pretended = plan_case(request, ApprovedCatalogue())
    assert pretended.result.plan is not None
    monkeypatch.setattr(recovery_sessions, "plan_with_rules", lambda *_: pretended)

    created = sessions.create(example.case(), example.preferences())
    with pytest.raises(UnverifiedPlan):
        sessions.make_plan(created.session.id, created.access_key)
    assert (count(engine, "plans"), count(engine, "rule_catalogues")) == (0, 0)


def test_a_stored_copy_cannot_verify_a_rule(sessions: RecoverySessions, database: Database):
    """Even if a copy says "verified", only the files decide."""
    example = next(e for e in get_catalogue().examples() if e.id == "flood_phone_only")
    pretending = RecoverySessions(database, ApprovedCatalogue())
    created = pretending.create(example.case(), example.preferences())
    owner = (created.session.id, created.access_key)
    used = {s.route for s in pretending.make_plan(*owner).response.result.plan.steps}

    check = sessions.plan(*owner, 1).check
    assert not check.is_current
    assert used - VERIFIED  # Otherwise this would prove nothing.
    assert set(check.unusable_routes) >= used - VERIFIED
    assert sessions.make_plan(*owner).response.result.plan is None


# Failures


def test_a_failure_while_saving_leaves_nothing_behind(
    sessions: RecoverySessions, engine: Engine, monkeypatch: pytest.MonkeyPatch
):
    owner = start(sessions)
    sessions.make_plan(*owner)
    before = sessions.history(*owner)

    def broken(*_):
        raise RuntimeError("power cut")

    monkeypatch.setattr(OpenSession, "add_event", broken)
    with pytest.raises(RuntimeError, match="power cut"):
        sessions.record_event(*owner, REFUSAL, based_on=1)
    assert sessions.history(*owner) == before
    monkeypatch.setattr(OpenSession, "_add_options", broken)
    other = start(sessions, "plan_choices")
    with pytest.raises(RuntimeError, match="power cut"):
        sessions.make_plan(*other)
    assert sessions.load(*other).plan is None


def test_no_connection_is_held_while_planning(
    sessions: RecoverySessions, engine: Engine, monkeypatch: pytest.MonkeyPatch
):
    held = []

    def watched(name: str):
        original = getattr(recovery_sessions, name)

        def run(*args):
            held.append(engine.pool.checkedout())
            return original(*args)

        monkeypatch.setattr(recovery_sessions, name, run)

    watched("plan_with_rules")
    watched("replan_from")
    owner = start(sessions)
    sessions.make_plan(*owner)
    sessions.record_event(*owner, REFUSAL, based_on=1)
    assert held == [0, 0]
    assert engine.pool.checkedout() == 0


def test_two_events_at_once_do_not_overwrite_each_other(
    sessions: RecoverySessions, monkeypatch: pytest.MonkeyPatch
):
    owner = start(sessions)
    sessions.make_plan(*owner)
    original = recovery_sessions.replan_from
    found = ItemFound(type="item_found", item="EX_NEIGHBOUR_STATEMENT")

    def slow(*args):
        """While this one is planning, another tab saves its event first."""
        monkeypatch.setattr(recovery_sessions, "replan_from", original)
        sessions.record_event(*owner, found, based_on=1)
        return original(*args)

    monkeypatch.setattr(recovery_sessions, "replan_from", slow)
    with pytest.raises(SessionChanged):
        sessions.record_event(*owner, REFUSAL, based_on=1)
    history = sessions.history(*owner)
    assert [entry.event for entry in history.events] == [found]
    assert len(history.revisions) == len(history.plans) == 2
    with pytest.raises(SessionChanged):  # The same event again, for example a double click.
        sessions.record_event(*owner, found, based_on=1)


def test_an_unknown_version(sessions: RecoverySessions):
    with pytest.raises(PlanNotFound):
        sessions.plan(*start(sessions), 1)


def test_nothing_is_reported_as_saved_without_a_database():
    from app.config import get_settings

    settings = get_settings().model_copy(update={"database_connect_timeout_seconds": 1})
    unreachable = Database(build_engine("postgresql+psycopg://nobody@127.0.0.1:1/none", settings))
    with pytest.raises(DatabaseUnavailable):
        start(RecoverySessions(unreachable, get_catalogue()))


def test_slow_queries_are_stopped(engine: Engine):
    from app.config import get_settings

    settings = get_settings().model_copy(update={"database_statement_timeout_seconds": 1})
    impatient = build_engine(engine.url.render_as_string(hide_password=False), settings)
    with pytest.raises(DatabaseUnavailable), Database(impatient).transaction() as db:
        db.execute(text("SELECT pg_sleep(5)"))
    impatient.dispose()


def test_records_of_another_format_are_not_guessed(sessions: RecoverySessions, engine: Engine):
    owner = start(sessions)
    sessions.make_plan(*owner)
    with engine.begin() as connection:
        connection.execute(text("UPDATE plans SET format = 99"))
    with pytest.raises(UnreadableRecord):
        sessions.plan(*owner, 1)
    with engine.begin() as connection:
        connection.execute(text("UPDATE plans SET format = 1, snapshot = '{}'"))
    with pytest.raises(UnreadableRecord):
        sessions.plan(*owner, 1)


# Rules that PostgreSQL itself enforces


def test_errors_and_logs_contain_no_case(
    database: Database, sessions: RecoverySessions, caplog: pytest.LogCaptureFixture
):
    caplog.set_level(logging.INFO, logger="sqlalchemy")
    owner = start(sessions)
    sessions.make_plan(*owner)
    secret = "SECRET_VALUE_OF_A_CASE"
    with pytest.raises(DatabaseError) as error, database.transaction() as db:
        db.add(
            SessionRow(owner_id=uuid4(), dataset="official", scenario_id=secret, expires_at=LATE)
        )
    assert str(error.value) == "IntegrityError 23514"
    assert secret not in "".join(traceback.format_exception(error.value))
    assert "INSERT INTO recovery_sessions" in caplog.text  # Statements are logged on request,
    for value in (secret, "EX_BIRTH_RECORD", owner[1]):  # but never with their values.
        assert value not in caplog.text


@pytest.fixture
def stored(sessions: RecoverySessions, engine: Engine) -> dict[str, object]:
    mine, other = start(sessions), start(sessions, "deadlock")
    plan = sessions.make_plan(*mine)
    sessions.make_plan(*other)
    return {
        "mine": mine[0],
        "other": other[0],
        "plan": plan.id,
        "hash": plan.basis.catalogue_hash,
        "nobody": uuid4(),
    }


INSERT_PLAN = """
    INSERT INTO plans (id, session_id, version, case_revision, dataset, catalogue_hash, as_of,
                       rule_max_age_days, outcome, format, snapshot)
    SELECT gen_random_uuid(), {session}, {version}, {revision}, {dataset}, {hash}, as_of,
           rule_max_age_days, {outcome}, format, snapshot FROM plans WHERE id = :plan
"""


def insert_plan(**changes: str) -> str:
    values = {
        "session": ":mine",
        "version": "2",
        "revision": "1",
        "dataset": "'synthetic'",
        "hash": ":hash",
        "outcome": "'blocked'",
    }
    return INSERT_PLAN.format(**(values | changes))


INSERT_EVENT = """
    INSERT INTO replanning_events
        (session_id, previous_version, resulting_version, event_type, format, event, changes)
    VALUES (:mine, {before}, {after}, 'item_found', 1, '{{}}', '{{}}')
"""
UPDATE_ACTION = "UPDATE plan_actions SET {change} WHERE plan_id = :plan AND rank = 0"


@pytest.mark.parametrize(
    ("statement", "constraint"),
    [
        (insert_plan(version="1"), "uq_plans_session_id_version"),
        (insert_plan(version="0"), "ck_plans_version"),
        (insert_plan(revision="2"), "fk_plans_session_id_case_revision"),
        (insert_plan(session=":nobody"), "fk_plans_session_id"),
        (insert_plan(hash="repeat('0', 64)"), "fk_plans_catalogue_hash_dataset"),
        # A plan with real rules cannot enter a fictional session, nor the other way round.
        (insert_plan(dataset="'official'"), "fk_plans_"),
        (insert_plan(outcome="'guaranteed'"), "ck_plans_outcome"),
        (INSERT_EVENT.format(before=1, after=2), "fk_replanning_events_resulting_version"),
        (INSERT_EVENT.format(before=0, after=1), "fk_replanning_events_previous_version"),
        (INSERT_EVENT.format(before=1, after=1), "ck_replanning_events_versions"),
        ("DELETE FROM rule_catalogues", "fk_plans_catalogue_hash_dataset"),
        ("UPDATE rule_catalogues SET hash = 'x'", "ck_rule_catalogues_hash"),
        ("UPDATE recovery_sessions SET scenario_id = NULL", "ck_recovery_sessions_scenario"),
        (
            "UPDATE recovery_sessions SET updated_at = created_at - interval '1 day'",
            "ck_recovery_sessions_updated_at",
        ),
        ("UPDATE session_owners SET key_hash = ''", "ck_session_owners_key_hash"),
        ("UPDATE session_owners SET key_hash = decode(repeat('00', 32), 'hex')", "key_hash"),
        ("UPDATE recovery_sessions SET owner_id = :nobody", "fk_recovery_sessions_owner_id"),
        ("UPDATE recovery_sessions SET incident = 'a long story'", "ck_recovery_sessions_incident"),
        ("UPDATE recovery_sessions SET expires_at = created_at", "ck_recovery_sessions_expires"),
        ("UPDATE case_revisions SET case_state = NULL", "case_state"),
        ("UPDATE case_revisions SET case_state = '[]'", "ck_case_revisions_case_state"),
        (UPDATE_ACTION.format(change="duration_days = -1"), "ck_plan_actions_duration_days"),
        (UPDATE_ACTION.format(change="order_in_day = 0"), "ck_plan_actions_place"),
        (UPDATE_ACTION.format(change="route_id = 'same'"), "uq_plan_actions_plan_id_rank_route"),
    ],
)
def test_the_database_refuses_inconsistent_rows(
    engine: Engine, stored: dict, statement: str, constraint: str
):
    used = {name: value for name, value in stored.items() if f":{name}" in statement}
    with pytest.raises(IntegrityError) as error, engine.begin() as connection:
        connection.execute(text(statement), used)
    assert constraint in str(error.value.orig)


def test_a_valid_row_passes_the_same_checks(engine: Engine, stored: dict):
    """Shows that the statements above fail for the reason they name."""
    values = {name: stored[name] for name in ("mine", "hash", "plan")}
    with engine.begin() as connection:
        connection.execute(text(insert_plan()), values)
        event = INSERT_EVENT.format(before=1, after=2)
        connection.execute(text(event), {"mine": stored["mine"]})


def test_times_are_utc_and_move_forward(sessions: RecoverySessions, engine: Engine):
    owner = start(sessions)
    created = sessions.load(*owner).session
    plan = sessions.make_plan(*owner)
    updated = sessions.load(*owner).session
    for moment in (created.created_at, created.updated_at, plan.created_at, updated.updated_at):
        assert moment.utcoffset() == timedelta(0)
        assert moment.astimezone(UTC).date() >= date(2026, 1, 1)
    assert created.created_at == updated.created_at <= created.updated_at < updated.updated_at
    with Session(engine) as db:
        assert db.scalar(select(PlanRow.as_of)) == plan.response.result.as_of
