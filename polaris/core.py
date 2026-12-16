from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import combinations
from typing import Any

MIN_CONNECTION_MINUTES = 15
MAX_DUTY_SPAN_MINUTES = 90
MAX_LEGS_PER_DUTY = 3
MAX_CREWS = 2
BASE_SNAPSHOT = "base"

STATUS_COMPLETE = "COMPLETE"
STATUS_PARTIAL = "PARTIAL"


@dataclass(frozen=True)
class Leg:
    id: str
    origin: str
    destination: str
    depart: int
    arrive: int


@dataclass(frozen=True)
class Duty:
    id: str
    leg_ids: tuple[str, ...]


@dataclass(frozen=True)
class Update:
    name: str
    leg_id: str
    depart: int
    arrive: int


@dataclass(frozen=True)
class Problem:

    legs: Mapping[str, Leg]
    duties: Mapping[str, Duty]
    updates: tuple[Update, ...]

    @property
    def snapshot_names(self) -> list[str]:
        """``base`` followed by one snapshot per update, in input order."""
        return [BASE_SNAPSHOT, *(update.name for update in self.updates)]


@dataclass(frozen=True)
class Selection:

    selected: tuple[str, ...]
    uncovered: tuple[str, ...]
    status: str
    covered: int
    wait: int


def load_problem(data: Mapping[str, Any]) -> Problem:
    if not isinstance(data, Mapping):
        raise ValueError("input must be a JSON object")

    legs: dict[str, Leg] = {}
    for raw in data.get("legs") or []:
        try:
            leg = Leg(
                id=str(raw["id"]),
                origin=str(raw["origin"]),
                destination=str(raw["destination"]),
                depart=int(raw["depart"]),
                arrive=int(raw["arrive"]),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"malformed leg entry {raw!r}: {exc}") from exc
        if leg.id in legs:
            raise ValueError(f"duplicate leg ID {leg.id!r}")
        legs[leg.id] = leg

    proposals = data.get("proposals") or {}
    if not isinstance(proposals, Mapping):
        raise ValueError("proposals must be a JSON object")

    duties: dict[str, Duty] = {}
    for duty_id, raw_leg_ids in proposals.items():
        if isinstance(raw_leg_ids, (str, bytes)) or not isinstance(
            raw_leg_ids, Sequence
        ):
            raise ValueError(f"duty {duty_id!r} must be a list of leg IDs")
        leg_ids = tuple(str(leg_id) for leg_id in raw_leg_ids)
        if not 1 <= len(leg_ids) <= MAX_LEGS_PER_DUTY:
            raise ValueError(
                f"duty {duty_id!r} must contain 1-{MAX_LEGS_PER_DUTY} legs"
            )
        if len(set(leg_ids)) != len(leg_ids):
            raise ValueError(f"duty {duty_id!r} repeats a leg")
        for leg_id in leg_ids:
            if leg_id not in legs:
                raise ValueError(f"duty {duty_id!r} references unknown leg {leg_id!r}")
        duties[str(duty_id)] = Duty(str(duty_id), leg_ids)

    updates: list[Update] = []
    seen_names: set[str] = set()
    for raw in data.get("updates") or []:
        try:
            update = Update(
                name=str(raw["name"]),
                leg_id=str(raw["leg"]),
                depart=int(raw["depart"]),
                arrive=int(raw["arrive"]),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"malformed update entry {raw!r}: {exc}") from exc
        if update.name == BASE_SNAPSHOT:
            raise ValueError("an update may not be named 'base'")
        if update.name in seen_names:
            raise ValueError(f"duplicate update name {update.name!r}")
        if update.leg_id not in legs:
            raise ValueError(f"update {update.name!r} references unknown leg {update.leg_id!r}")
        seen_names.add(update.name)
        updates.append(update)

    return Problem(legs=legs, duties=duties, updates=tuple(updates))


def timetable_at(problem: Problem, snapshot: str) -> dict[str, Leg]:
    """Return the timetable for ``base`` or for an update snapshot.

    Updates accumulate: snapshot ``u3`` includes ``u1``, ``u2`` and ``u3``.
    Origin and destination never change, only ``depart`` and ``arrive``.
    """
    if snapshot == BASE_SNAPSHOT:
        return dict(problem.legs)

    timetable = dict(problem.legs)
    for update in problem.updates:
        previous = timetable[update.leg_id]
        timetable[update.leg_id] = Leg(
            id=previous.id,
            origin=previous.origin,
            destination=previous.destination,
            depart=update.depart,
            arrive=update.arrive,
        )
        if update.name == snapshot:
            return timetable

    raise KeyError(f"unknown snapshot {snapshot!r}")


def duty_problems(duty: Duty, timetable: Mapping[str, Leg]) -> list[str]:
    """Return every reason ``duty`` cannot be flown against ``timetable``.

    An empty list means the duty is legal. Messages are human-readable and are
    reused by the validator so a rejected plan says exactly what is wrong.
    """
    problems: list[str] = []

    if not 1 <= len(duty.leg_ids) <= MAX_LEGS_PER_DUTY:
        problems.append(
            f"has {len(duty.leg_ids)} legs, expected 1-{MAX_LEGS_PER_DUTY}"
        )
        return problems
    if len(set(duty.leg_ids)) != len(duty.leg_ids):
        problems.append("repeats a leg")

    resolved: list[Leg] = []
    for leg_id in duty.leg_ids:
        leg = timetable.get(leg_id)
        if leg is None:
            problems.append(f"uses unknown leg {leg_id!r}")
            continue
        resolved.append(leg)

    if len(resolved) != len(duty.leg_ids):
        return problems

    for leg in resolved:
        if leg.depart >= leg.arrive:
            problems.append(
                f"leg {leg.id} departs at {leg.depart} but arrives at {leg.arrive}"
            )

    for previous, following in zip(resolved, resolved[1:]):
        if previous.destination != following.origin:
            problems.append(
                f"connection {previous.id}->{following.id} does not meet at one "
                f"station ({previous.destination} != {following.origin})"
            )
            continue
        gap = following.depart - previous.arrive
        if gap < MIN_CONNECTION_MINUTES:
            problems.append(
                f"connection {previous.id}->{following.id} leaves {gap} min, "
                f"needs {MIN_CONNECTION_MINUTES}"
            )

    span = resolved[-1].arrive - resolved[0].depart
    if span > MAX_DUTY_SPAN_MINUTES:
        problems.append(
            f"spans {span} min, limit is {MAX_DUTY_SPAN_MINUTES}"
        )

    return problems


def duty_wait(duty: Duty, timetable: Mapping[str, Leg]) -> int:
    """Total waiting time between consecutive legs of a legal duty."""
    legs = [timetable[leg_id] for leg_id in duty.leg_ids]
    return sum(
        following.depart - previous.arrive
        for previous, following in zip(legs, legs[1:])
    )


def choose_plan(problem: Problem, timetable: Mapping[str, Leg]) -> Selection:
    legal = [
        duty
        for duty in problem.duties.values()
        if not duty_problems(duty, timetable)
    ]
    waits = {duty.id: duty_wait(duty, timetable) for duty in legal}

    best_key: tuple[int, int, int, tuple[str, ...]] | None = None
    best: tuple[Duty, ...] = ()

    def consider(subset: tuple[Duty, ...]) -> None:
        nonlocal best_key, best
        covered = {leg_id for duty in subset for leg_id in duty.leg_ids}
        key = (
            -len(covered),
            len(subset),
            sum(waits[duty.id] for duty in subset),
            tuple(sorted(duty.id for duty in subset)),
        )
        if best_key is None or key < best_key:
            best_key = key
            best = subset

    consider(())
    for duty in legal:
        consider((duty,))
    for first, second in combinations(legal, 2):
        if set(first.leg_ids).isdisjoint(second.leg_ids):
            consider((first, second))

    covered = {leg_id for duty in best for leg_id in duty.leg_ids}
    uncovered = tuple(leg_id for leg_id in timetable if leg_id not in covered)
    return Selection(
        selected=tuple(sorted(duty.id for duty in best)),
        uncovered=uncovered,
        status=STATUS_COMPLETE if not uncovered else STATUS_PARTIAL,
        covered=len(covered),
        wait=sum(waits[duty.id] for duty in best),
    )
