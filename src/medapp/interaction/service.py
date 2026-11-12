import operator
import re
from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from itertools import combinations, product
from typing import Any

from sqlmodel import Session, col, func, select

from medapp.interaction.models import Interaction, InteractionObject, PatientRule
from medapp.object.models import Object, ObjectClass

from .shemas import (
    AllergyAlert,
    CheckRequest,
    CheckResult,
    InteractionMatch,
    InteractionRead,
    ObjectRead,
    Patient,
    PatientCheckResult,
    Unmapped,
)

DRUG_TYPE = "substance"
CLASS_TYPE = "class"
DISEASE_TYPE = "disease"

# "кларитромицин 500", "ибупрофен 200 мг" -> drop everything from the first number on
_DOSE_SUFFIX = re.compile(r"\s+\d.*$")


class ObjectsNotFoundError(Exception):
    def __init__(self, missing_names: Iterable[str]) -> None:
        self.missing_names = sorted(missing_names)

        super().__init__(f"Objects not found: {self.missing_names}")


def to_read(obj: Object) -> ObjectRead:
    assert obj.id is not None
    return ObjectRead(id=obj.id, name=obj.name, type=obj.type)


def _interaction_read(interaction: Interaction) -> InteractionRead:
    assert interaction.id is not None
    return InteractionRead(id=interaction.id, comment=interaction.comment, level=interaction.level)


def _dedupe(objects: Iterable[Object]) -> list[Object]:
    seen: dict[int | None, Object] = {}
    for obj in objects:
        seen.setdefault(obj.id, obj)
    return list(seen.values())


def get_objects(*, session: Session, objects_names: list[str]) -> list[Object]:
    """Case-insensitive lookup; result keeps the order of the request, without duplicates."""
    requested = {name.strip().casefold(): name for name in objects_names}

    statement = select(Object).where(func.casefold(Object.name).in_(requested.keys()))
    by_name: dict[str, list[Object]] = defaultdict(list)
    for obj in session.exec(statement).all():
        by_name[obj.name.casefold()].append(obj)

    missing = [original for key, original in requested.items() if key not in by_name]
    if missing:
        raise ObjectsNotFoundError(missing)

    return [obj for key in requested for obj in by_name[key]]


def get_object_keys(*, session: Session, objects: Sequence[Object]) -> dict[int, set[int]]:
    """Each object maps to itself plus all classes it belongs to."""
    keys: dict[int, set[int]] = {}
    for obj in objects:
        assert obj.id is not None
        keys[obj.id] = {obj.id}

    statement = select(ObjectClass).where(col(ObjectClass.object_id).in_(keys.keys()))
    for row in session.exec(statement).all():
        keys[row.object_id].add(row.class_id)

    return keys


def get_participants(*, session: Session, object_ids: Iterable[int]) -> dict[int, set[int]]:
    """All participants of every interaction that involves at least one of object_ids."""
    related = select(InteractionObject.interaction_id).where(
        col(InteractionObject.object_id).in_(list(object_ids))
    )
    statement = select(InteractionObject).where(col(InteractionObject.interaction_id).in_(related))

    participants: dict[int, set[int]] = defaultdict(set)
    for row in session.exec(statement).all():
        participants[row.interaction_id].add(row.object_id)
    return participants


def is_triggered(members: set[int], first_keys: set[int], second_keys: set[int]) -> bool:
    """
    The pair triggers the interaction when both objects contribute to it and together
    they cover all its participants. A single-participant interaction (e.g. a class)
    means two different members of that participant are dangerous together.
    """
    first_side = members & first_keys
    second_side = members & second_keys
    return bool(first_side) and bool(second_side) and members <= first_side | second_side


def match_pairs(
    *, session: Session, pairs: Sequence[tuple[Object, Object]]
) -> list[InteractionMatch]:
    """Every interaction triggered by each (first, second) pair, in pair order."""
    if not pairs:
        return []

    objects = _dedupe(obj for pair in pairs for obj in pair)
    keys = get_object_keys(session=session, objects=objects)
    all_keys = set().union(*keys.values())
    participants = get_participants(session=session, object_ids=all_keys)
    if not participants:
        return []

    interactions = {
        interaction.id: interaction
        for interaction in session.exec(
            select(Interaction).where(col(Interaction.id).in_(participants.keys()))
        ).all()
    }
    member_ids = set().union(*participants.values())
    members = {
        obj.id: to_read(obj)
        for obj in session.exec(select(Object).where(col(Object.id).in_(member_ids))).all()
    }

    matches: list[InteractionMatch] = []
    for first, second in pairs:
        assert first.id is not None and second.id is not None
        kind = "drug-disease" if second.type == DISEASE_TYPE else "drug-drug"
        for interaction_id, interaction_members in sorted(participants.items()):
            if is_triggered(interaction_members, keys[first.id], keys[second.id]):
                matches.append(
                    InteractionMatch(
                        kind=kind,
                        first_object=to_read(first),
                        second_object=to_read(second),
                        interaction=_interaction_read(interactions[interaction_id]),
                        participants=[members[i] for i in sorted(interaction_members)],
                    )
                )
    return matches


def find_matches(*, session: Session, substances: list[str]) -> CheckResult:
    """GET /check: every pair of objects given by name; unknown names are an error."""
    objects = get_objects(session=session, objects_names=substances)
    pairs = list(combinations(objects, 2))
    return CheckResult(interactions=match_pairs(session=session, pairs=pairs))


# ---------- POST /check: drugs + patient context ----------


def _find_by_name(*, session: Session, text: str, types: Iterable[str]) -> Object | None:
    """Case-insensitive exact name; if not found, retry without a trailing dose ('… 500 мг')."""
    candidates = [text.strip().casefold()]
    stripped = _DOSE_SUFFIX.sub("", candidates[0])
    if stripped and stripped != candidates[0]:
        candidates.append(stripped)

    for candidate in candidates:
        statement = (
            select(Object)
            .where(func.casefold(Object.name) == candidate)
            .where(col(Object.type).in_(list(types)))
            .order_by(col(Object.id))
        )
        obj = session.exec(statement).first()
        if obj is not None:
            return obj
    return None


def resolve_drugs(*, session: Session, req: CheckRequest) -> tuple[list[Object], list[Unmapped]]:
    drugs: list[Object] = []
    unmapped: list[Unmapped] = []

    for index, item in enumerate(req.items):
        field = f"items[{index}]"
        if item.product_id is not None:
            # There is no products table yet, so a product can't be expanded into substances.
            unmapped.append(
                Unmapped(
                    field=field,
                    value=str(item.product_id),
                    reason="trade products are not supported yet",
                )
            )
        elif item.substance_id is not None:
            obj = session.get(Object, item.substance_id)
            if obj is None or obj.type != DRUG_TYPE:
                unmapped.append(
                    Unmapped(field=field, value=str(item.substance_id), reason="unknown substance")
                )
            else:
                drugs.append(obj)
        else:
            assert item.text is not None
            found = _find_by_name(session=session, text=item.text, types=[DRUG_TYPE])
            if found is None:
                unmapped.append(Unmapped(field=field, value=item.text, reason="not recognized"))
            else:
                drugs.append(found)

    return _dedupe(drugs), unmapped


_OPERATORS: dict[str, tuple[str, Callable[[Any, Any], bool]]] = {
    "lt": ("<", operator.lt),
    "le": ("<=", operator.le),
    "gt": (">", operator.gt),
    "ge": (">=", operator.ge),
    "eq": ("=", operator.eq),
}


def _rule_applies(rule: PatientRule, patient: Patient) -> bool:
    """None (unknown) never triggers a rule; a malformed rule is skipped, not a 500."""
    if rule.parameter not in Patient.model_fields or rule.operator not in _OPERATORS:
        return False
    actual = getattr(patient, rule.parameter)
    if actual is None or isinstance(actual, list):
        return False

    expected: Any
    if isinstance(actual, bool):  # before int: bool is a subclass of int
        expected = rule.value.strip().casefold() in {"1", "true"}
    elif isinstance(actual, int | float):
        try:
            expected = float(rule.value)
        except ValueError:
            return False
    else:
        expected = rule.value.strip()

    return bool(_OPERATORS[rule.operator][1](actual, expected))


def resolve_conditions(
    *, session: Session, patient: Patient
) -> dict[int, tuple[Object, list[str]]]:
    """
    Patient conditions as disease objects, each with the reasons it applies:

    - ICD-10 diagnoses. A code matches the same entry or its parent category:
      'E11.9' -> 'E11'; 'N18.5' -> 'N18.5' and 'N18'.
    - `patient_rules` rows, e.g. egfr < 60 -> 'N18', potassium_mmol > 5.0 -> 'E87.5'.
    """
    conditions: dict[int, tuple[Object, list[str]]] = {}

    def add(obj: Object, reason: str) -> None:
        assert obj.id is not None
        reasons = conditions.setdefault(obj.id, (obj, []))[1]
        if reason not in reasons:
            reasons.append(reason)

    if patient.icd10:
        codes = {
            obj.name: obj
            for obj in session.exec(
                select(Object)
                .where(Object.type == DISEASE_TYPE)
                .where(
                    col(Object.name).in_(
                        {c for code in patient.icd10 for c in (code, code.split(".", 1)[0])}
                    )
                )
            ).all()
        }
        for code in patient.icd10:
            for candidate in (code, code.split(".", 1)[0]):
                if candidate in codes:
                    add(codes[candidate], f"icd10 {code}")

    statement = (
        select(PatientRule, Object)
        .join(Object, col(Object.id) == col(PatientRule.object_id))
        .order_by(col(PatientRule.id))
    )
    for rule, obj in session.exec(statement).all():
        if _rule_applies(rule, patient):
            symbol = _OPERATORS[rule.operator][0]
            actual = getattr(patient, rule.parameter)
            add(obj, f"{rule.parameter} {actual} {symbol} {rule.value}")

    return dict(sorted(conditions.items()))


def check_allergies(
    *, session: Session, drugs: Sequence[Object], patient: Patient
) -> tuple[list[AllergyAlert], list[Unmapped]]:
    """An allergen may be a substance or a whole class (e.g. 'НПВС')."""
    if not patient.allergies:
        return [], []

    keys = get_object_keys(session=session, objects=drugs) if drugs else {}
    alerts: list[AllergyAlert] = []
    unmapped: list[Unmapped] = []

    for index, name in enumerate(patient.allergies):
        allergen = _find_by_name(session=session, text=name, types=[DRUG_TYPE, CLASS_TYPE])
        if allergen is None:
            unmapped.append(
                Unmapped(field=f"patient.allergies[{index}]", value=name, reason="not recognized")
            )
            continue
        for drug in drugs:
            assert drug.id is not None
            if allergen.id in keys[drug.id]:
                alerts.append(AllergyAlert(drug=to_read(drug), allergen=to_read(allergen)))

    return alerts, unmapped


def check_with_context(*, session: Session, req: CheckRequest) -> PatientCheckResult:
    """
    POST /check. Drug-drug for every pair of recognized drugs; with `patient` also
    drug-disease (ICD-10) and allergies. Unrecognized input goes to `unmapped`
    instead of failing the whole request.

    Patient parameters (eGFR, potassium, QTc, age, pregnancy, ...) work only through
    `patient_rules` rows. Not used yet: route, daily_dose_mg.
    """
    drugs, unmapped = resolve_drugs(session=session, req=req)

    pairs: list[tuple[Object, Object]] = list(combinations(drugs, 2))
    alerts: list[AllergyAlert] = []
    conditions: dict[int, tuple[Object, list[str]]] = {}

    if req.patient is not None:
        conditions = resolve_conditions(session=session, patient=req.patient)
        pairs.extend(product(drugs, (obj for obj, _ in conditions.values())))
        alerts, allergy_unmapped = check_allergies(
            session=session, drugs=drugs, patient=req.patient
        )
        unmapped.extend(allergy_unmapped)

    matches = match_pairs(session=session, pairs=pairs)
    for match in matches:
        if match.kind == "drug-disease":
            match.patient_reasons = conditions[match.second_object.id][1]

    return PatientCheckResult(
        drugs=[to_read(d) for d in drugs],
        interactions=matches,
        allergy_alerts=alerts,
        unmapped=unmapped,
    )
