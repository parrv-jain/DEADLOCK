"""Reads rule files and reports every problem at once, naming the file and field."""

import difflib
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ValidationError

from app.rules.models import (
    AnswerType,
    Dataset,
    Item,
    ItemKind,
    Rule,
    RuleSet,
    evidence_gaps,
)

SECTIONS = ("dataset", "items", "rules")
# Reserved by RFC 2606, so it can never be a real government site.
SYNTHETIC_HOST_SUFFIX = ".invalid"


@dataclass(frozen=True)
class Problem:
    file: str
    field: str
    message: str

    def __str__(self) -> str:
        return ": ".join(part for part in (self.file, self.field, self.message) if part)


class RuleLoadError(Exception):
    def __init__(self, problems: list[Problem]) -> None:
        self.problems = problems
        super().__init__("\n".join(str(problem) for problem in problems))


class _UniqueKeyLoader(yaml.SafeLoader):
    """PyYAML silently keeps the last of two equal keys, which could drop a requirement."""

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Any, Any]:
        seen: set[str] = set()
        for key, _ in node.value:
            if isinstance(key, yaml.ScalarNode) and key.tag != "tag:yaml.org,2002:merge":
                if key.value in seen:
                    raise yaml.constructor.ConstructorError(
                        None, None, f"'{key.value}' appears twice", key.start_mark
                    )
                seen.add(key.value)
        return super().construct_mapping(node, deep)


@dataclass(frozen=True)
class _Located[T: BaseModel]:
    file: str
    field: str
    value: T


def load_rules(path: Path, today: date) -> RuleSet:
    """Load one YAML file, or every YAML file under a folder. Raises RuleLoadError."""
    if not path.exists():
        raise RuleLoadError([Problem(str(path), "", "file or folder not found")])
    files = (
        sorted(p for p in path.rglob("*") if p.suffix.lower() in {".yaml", ".yml"})
        if path.is_dir()
        else [path]
    )
    if not files:
        raise RuleLoadError([Problem(str(path), "", "no .yaml files found")])

    problems: list[Problem] = []
    datasets: list[_Located[Dataset]] = []
    items: list[_Located[Item]] = []
    rules: list[_Located[Rule]] = []
    written_ids: set[str] = set()
    all_readable = True
    for file in files:
        name = file.relative_to(path).as_posix() if path.is_dir() else file.name
        content = _read(file, name, problems)
        if content is None:
            all_readable = False
            continue
        datasets += _parse_dataset(name, content.get("dataset"), problems)
        items += _parse(name, "items", content.get("items"), Item, problems)
        rules += _parse(name, "rules", content.get("rules"), Rule, problems)
        written_ids |= _ids(content.get("items"))

    problems += _mixed_datasets(datasets)
    problems += _duplicates(items)
    problems += _duplicates(rules)
    known = {entry.value.id: entry.value for entry in items}
    dataset_of = {entry.file: entry.value for entry in datasets}
    for rule in rules:
        # Items in an unreadable file would all look unknown and bury the real error.
        if all_readable:
            problems += _check_references(rule, known, written_ids)
        problems += _check_sources(rule, dataset_of.get(rule.file), today)
        problems += _check_evidence(rule, dataset_of.get(rule.file))
    if problems:
        raise RuleLoadError(problems)
    return RuleSet(
        dataset=datasets[0].value,
        items=known,
        rules={e.value.id: e.value for e in rules if e.value.status != "rejected"},
        rejected={e.value.id: e.value for e in rules if e.value.status == "rejected"},
    )


def _read(file: Path, name: str, problems: list[Problem]) -> dict[str, Any] | None:
    try:
        # _UniqueKeyLoader extends SafeLoader, so this cannot construct arbitrary objects.
        content = yaml.load(file.read_text(encoding="utf-8"), Loader=_UniqueKeyLoader)
    except (yaml.YAMLError, UnicodeDecodeError, ValueError) as error:
        # ValueError: PyYAML raises it for impossible dates such as 2026-02-30.
        mark = getattr(error, "problem_mark", None)
        where = f"line {mark.line + 1}" if mark else ""
        reason = getattr(error, "problem", None) or str(error)
        problems.append(Problem(name, where, f"not valid YAML: {reason}"))
        return None
    if content is None:
        problems.append(Problem(name, "", "the file is empty"))
        return None
    if not isinstance(content, dict):
        problems.append(Problem(name, "", f"expected {', '.join(SECTIONS)} at the top level"))
        return None
    for key in content:
        if key not in SECTIONS:
            message = f"unknown section; use {', '.join(SECTIONS)}"
            problems.append(Problem(name, str(key), message))
    return content


def _parse_dataset(file: str, value: Any, problems: list[Problem]) -> list[_Located[Dataset]]:
    try:
        return [_Located(file, "dataset", Dataset(value))]
    except ValueError:
        problems.append(Problem(file, "dataset", f"must be one of: {', '.join(Dataset)}"))
        return []


def _mixed_datasets(datasets: list[_Located[Dataset]]) -> Iterator[Problem]:
    for entry in datasets[1:]:
        if entry.value is not datasets[0].value:
            message = f"{entry.value} cannot be mixed with {datasets[0].value} ({datasets[0].file})"
            yield Problem(entry.file, entry.field, message)


def _ids(entries: Any) -> set[str]:
    """IDs as written, so an item with an error elsewhere is not also reported as unknown."""
    if not isinstance(entries, list):
        return set()
    ids = (entry.get("id") for entry in entries if isinstance(entry, dict))
    return {item_id for item_id in ids if isinstance(item_id, str)}


def _parse[T: BaseModel](
    file: str, section: str, entries: Any, model: type[T], problems: list[Problem]
) -> list[_Located[T]]:
    if entries is None:
        return []
    if not isinstance(entries, list):
        problems.append(Problem(file, section, "expected a list"))
        return []
    parsed = []
    for index, entry in enumerate(entries):
        entry_id = entry.get("id") if isinstance(entry, dict) else None
        field = f"{section}[{index}]" + (f" ({entry_id})" if entry_id else "")
        try:
            parsed.append(_Located(file, field, model.model_validate(entry)))
        except ValidationError as error:
            for detail in error.errors():
                location = field + "".join(
                    f"[{part}]" if isinstance(part, int) else f".{part}" for part in detail["loc"]
                )
                message = detail["msg"].removeprefix("Value error, ")
                problems.append(Problem(file, location, message))
    return parsed


def _duplicates[T: Item | Rule](entries: list[_Located[T]]) -> Iterator[Problem]:
    first: dict[str, _Located[T]] = {}
    for entry in entries:
        earlier = first.setdefault(entry.value.id, entry)
        if earlier is not entry:
            message = f"already defined in {earlier.file} {earlier.field}"
            yield Problem(entry.file, f"{entry.field}.id", message)


def _check_references(
    entry: _Located[Rule], known: dict[str, Item], written_ids: set[str]
) -> Iterator[Problem]:
    """Circular requirements are valid: finding and breaking them is the point of DEADLOCK."""
    rule = entry.value

    def problem(field: str, message: str) -> Problem:
        return Problem(entry.file, f"{entry.field}.{field}", message)

    def unknown(item: str) -> bool:
        return item not in written_ids

    if unknown(rule.obtains):
        yield problem("obtains", _unknown_item(rule.obtains, written_ids))
    elif (item := known.get(rule.obtains)) and item.kind is ItemKind.FACT:
        yield problem("obtains", "a fact cannot be obtained by a route")

    for g, group in enumerate(rule.requires):
        for i, item_id in enumerate(group.items):
            field = f"requires[{g}].items[{i}]"
            if unknown(item_id):
                yield problem(field, _unknown_item(item_id, written_ids))
            elif (item := known.get(item_id)) and item.answer is AnswerType.NUMBER:
                yield problem(field, f"{item_id} is a number; test it under 'eligibility'")
            elif item and item.kind is ItemKind.BENEFIT:
                yield problem(field, f"{item_id} is a benefit, which cannot be used as evidence")

    for c, condition in enumerate(rule.eligibility):
        field = f"eligibility[{c}]"
        if unknown(condition.fact):
            yield problem(f"{field}.fact", _unknown_item(condition.fact, written_ids))
        elif item := known.get(condition.fact):
            if item.kind is not ItemKind.FACT:
                yield problem(f"{field}.fact", f"{item.id} is not a fact; put it under 'requires'")
            elif item.answer is not condition.answer_type:
                expected = "equals" if item.answer is AnswerType.YES_NO else "minimum or maximum"
                yield problem(field, f"{item.id} is a {item.answer} fact, so use {expected}")


def _unknown_item(item: str, known: Iterable[str]) -> str:
    close = difflib.get_close_matches(item, sorted(known), n=1)
    return f"unknown item {item}" + (f"; did you mean {close[0]}?" if close else "")


def _check_sources(
    entry: _Located[Rule], dataset: Dataset | None, today: date
) -> Iterator[Problem]:
    for index, source in enumerate(entry.value.sources):
        field = f"{entry.field}.sources[{index}]"
        if source.checked_on and source.checked_on > today:
            message = f"{source.checked_on} is in the future"
            yield Problem(entry.file, f"{field}.checked_on", message)
        if source.accessed_on and source.accessed_on > today:
            message = f"{source.accessed_on} is in the future"
            yield Problem(entry.file, f"{field}.accessed_on", message)
        is_placeholder = (source.url.host or "").endswith(SYNTHETIC_HOST_SUFFIX)
        if dataset is Dataset.SYNTHETIC and not is_placeholder:
            message = f"synthetic rules must use a {SYNTHETIC_HOST_SUFFIX} address"
            yield Problem(entry.file, f"{field}.url", message)
        if dataset is Dataset.OFFICIAL and is_placeholder:
            yield Problem(entry.file, f"{field}.url", "official rules need a real address")


def _check_evidence(entry: _Located[Rule], dataset: Dataset | None) -> Iterator[Problem]:
    """A real rule must show what each part rests on. Invented ones have nothing to show."""
    if dataset is Dataset.OFFICIAL and entry.value.status == "verified":
        for gap in evidence_gaps(dict(entry.value)):
            yield Problem(entry.file, f"{entry.field}.status", f"cannot be verified: {gap}")
