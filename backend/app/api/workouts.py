"""Cloud workout session, routine, custom exercise, PR, and exercise history endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from typing import Any, Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.models.workout import (
    CustomExercise,
    PersonalRecord,
    WorkoutExercise,
    WorkoutRoutine,
    WorkoutSession,
    WorkoutSet,
)
from app.schemas.sync import SyncBatchResponse, SyncPullResponse
from app.schemas.workouts import (
    CustomExerciseCreate,
    CustomExerciseResponse,
    CustomExerciseSyncItem,
    CustomExerciseSyncRequest,
    ExerciseHistoryEntry,
    PersonalRecordResponse,
    PersonalRecordSyncItem,
    PersonalRecordSyncRequest,
    WorkoutExercisePayload,
    WorkoutExerciseResponse,
    WorkoutRoutineCreate,
    WorkoutRoutineResponse,
    WorkoutRoutineSyncItem,
    WorkoutRoutineSyncRequest,
    WorkoutSessionCreate,
    WorkoutSessionResponse,
    WorkoutSessionSyncItem,
    WorkoutSessionSyncRequest,
    WorkoutSetResponse,
)
from app.services.sync_engine import (
    normalize_iso_date,
    run_batch_sync,
    run_incremental_pull,
    to_aware_utc,
    to_naive_utc,
    utc_now_naive,
)

router = APIRouter(
    prefix="/api/v1/workouts",
    tags=["workouts"],
)


def _session_options() -> list[Any]:
    return [selectinload(WorkoutSession.exercises).selectinload(WorkoutExercise.sets)]


def _parse_route(raw: Optional[str]) -> Optional[list[dict[str, Any]]]:
    if not raw:
        return None
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, list) else None
    except Exception:
        return None


def _parse_json_list(raw: Optional[str]) -> list[Any]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, list) else []
    except Exception:
        return []


def _parse_json_dict(raw: Optional[str]) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def serialize_workout_session(row: WorkoutSession) -> WorkoutSessionResponse:
    exercises_out: list[WorkoutExerciseResponse] = []
    for ex in sorted(row.exercises, key=lambda e: (e.order_index, e.id or 0)):
        sets_out = [
            WorkoutSetResponse(
                id=s.id,
                set_index=s.set_index,
                reps=s.reps,
                weight_kg=s.weight_kg,
                set_kind=s.set_kind,
                rpe=s.rpe,
                duration_sec=s.duration_sec,
                distance_km=s.distance_km,
                note=s.note,
                left_reps=s.left_reps,
                right_reps=s.right_reps,
            )
            for s in sorted(ex.sets, key=lambda st: (st.set_index, st.id or 0))
        ]
        exercises_out.append(
            WorkoutExerciseResponse(
                id=ex.id,
                client_id=ex.client_id,
                exercise_key=ex.exercise_key,
                exercise_name=ex.exercise_name,
                primary_muscle=ex.primary_muscle,
                order_index=ex.order_index,
                incline=ex.incline,
                calories=ex.calories,
                sets=sets_out,
            )
        )

    return WorkoutSessionResponse(
        id=row.id,
        user_id=row.user_id,
        client_id=row.client_id,
        routine_client_id=row.routine_client_id,
        name=row.name,
        started_at=to_aware_utc(row.started_at) or datetime.now(timezone.utc),
        date=row.date,
        duration_sec=row.duration_sec,
        hr_avg=row.hr_avg,
        hr_max=row.hr_max,
        sleep_hours=row.sleep_hours,
        energy_level=row.energy_level,
        rating_stars=row.rating_stars,
        strain=row.strain,
        is_deload=row.is_deload,
        route=_parse_route(row.route_json),
        total_volume_kg=row.total_volume_kg,
        total_sets=row.total_sets,
        exercises=exercises_out,
        created_at=to_aware_utc(row.created_at) or datetime.now(timezone.utc),
        updated_at=to_aware_utc(row.updated_at) or datetime.now(timezone.utc),
        deleted_at=to_aware_utc(row.deleted_at),
    )


def serialize_routine(row: WorkoutRoutine) -> WorkoutRoutineResponse:
    return WorkoutRoutineResponse(
        id=row.id,
        user_id=row.user_id,
        client_id=row.client_id,
        name=row.name,
        group_name=row.group_name,
        color_hex=row.color_hex,
        archived=row.archived,
        config=_parse_json_dict(row.config_json),
        created_at=to_aware_utc(row.created_at) or datetime.now(timezone.utc),
        updated_at=to_aware_utc(row.updated_at) or datetime.now(timezone.utc),
        deleted_at=to_aware_utc(row.deleted_at),
    )


def serialize_custom_exercise(row: CustomExercise) -> CustomExerciseResponse:
    return CustomExerciseResponse(
        id=row.id,
        user_id=row.user_id,
        client_id=row.client_id,
        name=row.name,
        primary_muscle=row.primary_muscle,
        secondary_muscles=_parse_json_list(row.secondary_muscles_json),
        equipment=row.equipment,
        difficulty=row.difficulty,
        mode=row.mode,
        kind=row.kind,
        steps=_parse_json_list(row.steps_json),
        aliases=_parse_json_list(row.aliases_json),
        art=row.art,
        created_at=to_aware_utc(row.created_at) or datetime.now(timezone.utc),
        updated_at=to_aware_utc(row.updated_at) or datetime.now(timezone.utc),
        deleted_at=to_aware_utc(row.deleted_at),
    )


def serialize_pr(row: PersonalRecord) -> PersonalRecordResponse:
    return PersonalRecordResponse(
        id=row.id,
        user_id=row.user_id,
        client_id=row.client_id,
        exercise_key=row.exercise_key,
        exercise_name=row.exercise_name,
        pr_kind=row.pr_kind,
        best_value=row.best_value,
        one_rm_kg=row.one_rm_kg,
        achieved_at=to_aware_utc(row.achieved_at) or datetime.now(timezone.utc),
        source_session_client_id=row.source_session_client_id,
        created_at=to_aware_utc(row.created_at) or datetime.now(timezone.utc),
        updated_at=to_aware_utc(row.updated_at) or datetime.now(timezone.utc),
        deleted_at=to_aware_utc(row.deleted_at),
    )


def _populate_session_children(
    *,
    session: WorkoutSession,
    exercises_payload: list[WorkoutExercisePayload],
) -> set[str]:
    total_volume = 0.0
    total_sets = 0
    touched_keys: set[str] = set()
    used_ex_client_ids: set[str] = set()

    session.exercises = []
    for idx, ex_payload in enumerate(exercises_payload):
        ex_cid = (ex_payload.client_id or str(uuid.uuid4())).strip()
        while ex_cid in used_ex_client_ids:
            ex_cid = str(uuid.uuid4())
        used_ex_client_ids.add(ex_cid)

        ex_key = ex_payload.exercise_key.strip()
        touched_keys.add(ex_key)
        ex_model = WorkoutExercise(
            user_id=session.user_id,
            client_id=ex_cid,
            exercise_key=ex_key,
            exercise_name=ex_payload.exercise_name.strip(),
            primary_muscle=ex_payload.primary_muscle.strip(),
            order_index=ex_payload.order_index if ex_payload.order_index is not None else idx,
            incline=ex_payload.incline,
            calories=ex_payload.calories,
        )
        for s_idx, set_payload in enumerate(ex_payload.sets):
            if set_payload.set_kind != "warmup":
                total_sets += 1
                total_volume += set_payload.weight_kg * set_payload.reps
            ex_model.sets.append(
                WorkoutSet(
                    user_id=session.user_id,
                    set_index=s_idx,
                    reps=set_payload.reps,
                    weight_kg=set_payload.weight_kg,
                    set_kind=set_payload.set_kind,
                    rpe=set_payload.rpe,
                    duration_sec=set_payload.duration_sec,
                    distance_km=set_payload.distance_km,
                    note=set_payload.note,
                    left_reps=set_payload.left_reps,
                    right_reps=set_payload.right_reps,
                )
            )
        session.exercises.append(ex_model)

    session.total_volume_kg = round(total_volume, 2)
    session.total_sets = total_sets
    return touched_keys


def _recompute_auto_prs(
    db: Session,
    user_id: int,
    exercise_keys: set[str],
    now_naive: datetime,
) -> None:
    if not exercise_keys:
        return
    rows = db.scalars(
        select(WorkoutExercise)
        .join(WorkoutSession, WorkoutSession.id == WorkoutExercise.session_id)
        .where(
            WorkoutSession.user_id == user_id,
            WorkoutSession.deleted_at.is_(None),
            WorkoutExercise.exercise_key.in_(list(exercise_keys)),
        )
        .options(selectinload(WorkoutExercise.sets), selectinload(WorkoutExercise.session))
    ).all()

    best_by_key_kind: dict[tuple[str, str], dict[str, Any]] = {}
    for ex in rows:
        sess = ex.session
        for st in ex.sets:
            if st.set_kind == "warmup":
                continue
            if st.weight_kg > 0 and st.reps > 0:
                one_rm = round(st.weight_kg * (1.0 + st.reps / 30.0), 2)
                key = (ex.exercise_key, "weight")
                prev = best_by_key_kind.get(key)
                if prev is None or (st.weight_kg, one_rm) > (prev["best"], prev["one_rm"] or 0.0):
                    best_by_key_kind[key] = {
                        "name": ex.exercise_name,
                        "best": st.weight_kg,
                        "one_rm": one_rm,
                        "at": sess.started_at,
                        "session_cid": sess.client_id,
                    }
            if st.distance_km and st.distance_km > 0:
                key = (ex.exercise_key, "distance")
                prev = best_by_key_kind.get(key)
                if prev is None or st.distance_km > prev["best"]:
                    best_by_key_kind[key] = {
                        "name": ex.exercise_name,
                        "best": st.distance_km,
                        "one_rm": None,
                        "at": sess.started_at,
                        "session_cid": sess.client_id,
                    }
            if st.duration_sec and st.duration_sec > 0:
                key = (ex.exercise_key, "time")
                prev = best_by_key_kind.get(key)
                if prev is None or float(st.duration_sec) > prev["best"]:
                    best_by_key_kind[key] = {
                        "name": ex.exercise_name,
                        "best": float(st.duration_sec),
                        "one_rm": None,
                        "at": sess.started_at,
                        "session_cid": sess.client_id,
                    }
            if st.weight_kg == 0 and st.reps > 0:
                key = (ex.exercise_key, "reps")
                prev = best_by_key_kind.get(key)
                if prev is None or float(st.reps) > prev["best"]:
                    best_by_key_kind[key] = {
                        "name": ex.exercise_name,
                        "best": float(st.reps),
                        "one_rm": None,
                        "at": sess.started_at,
                        "session_cid": sess.client_id,
                    }

    existing_auto_prs = {
        (pr.exercise_key, pr.pr_kind): pr
        for pr in db.scalars(
            select(PersonalRecord).where(
                PersonalRecord.user_id == user_id,
                PersonalRecord.exercise_key.in_(list(exercise_keys)),
                PersonalRecord.client_id.like("auto-pr:%"),
            )
        ).all()
    }

    for (ex_key, pr_kind), data in best_by_key_kind.items():
        pr = existing_auto_prs.get((ex_key, pr_kind))
        if pr is None:
            pr = PersonalRecord(
                user_id=user_id,
                client_id=f"auto-pr:{ex_key}:{pr_kind}"[:64],
                exercise_key=ex_key,
                exercise_name=data["name"],
                pr_kind=pr_kind,
                best_value=data["best"],
                one_rm_kg=data["one_rm"],
                achieved_at=data["at"],
                source_session_client_id=data["session_cid"],
                created_at=now_naive,
                updated_at=now_naive,
                deleted_at=None,
            )
            db.add(pr)
        else:
            pr.exercise_name = data["name"]
            pr.best_value = data["best"]
            pr.one_rm_kg = data["one_rm"]
            pr.achieved_at = data["at"]
            pr.source_session_client_id = data["session_cid"]
            pr.deleted_at = None
            pr.updated_at = now_naive

    for key, pr in existing_auto_prs.items():
        if key not in best_by_key_kind and pr.deleted_at is None:
            pr.deleted_at = now_naive
            pr.updated_at = now_naive


# ---------------------------------------------------------------------------
# Workout Sessions
# ---------------------------------------------------------------------------


@router.post("/sessions", response_model=WorkoutSessionResponse, status_code=status.HTTP_201_CREATED)
def create_workout_session(
    payload: WorkoutSessionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cid = (payload.client_id or str(uuid.uuid4())).strip()
    existing = db.scalar(
        select(WorkoutSession)
        .where(
            WorkoutSession.user_id == current_user.id,
            WorkoutSession.client_id == cid,
        )
        .options(*_session_options())
    )
    if existing is not None:
        return serialize_workout_session(existing)

    now_naive = utc_now_naive()
    session = WorkoutSession(
        user_id=current_user.id,
        client_id=cid,
        routine_client_id=payload.routine_client_id,
        name=payload.name,
        started_at=to_naive_utc(payload.started_at) or now_naive,
        date=normalize_iso_date(payload.started_at, payload.date),
        duration_sec=payload.duration_sec,
        hr_avg=payload.hr_avg,
        hr_max=payload.hr_max,
        sleep_hours=payload.sleep_hours,
        energy_level=payload.energy_level,
        rating_stars=payload.rating_stars,
        strain=payload.strain,
        is_deload=payload.is_deload,
        route_json=json.dumps(payload.route) if payload.route is not None else None,
        created_at=now_naive,
        updated_at=now_naive,
        deleted_at=None,
    )
    touched_keys = _populate_session_children(session=session, exercises_payload=payload.exercises)
    db.add(session)
    db.flush()
    if payload.recalculate_prs and touched_keys:
        _recompute_auto_prs(db, current_user.id, touched_keys, now_naive)
    db.commit()
    db.refresh(session)
    return serialize_workout_session(session)


@router.get("/sessions", response_model=list[WorkoutSessionResponse])
def list_workout_sessions(
    start_date: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    end_date: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
    routine_client_id: Optional[str] = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = (
        select(WorkoutSession)
        .where(
            WorkoutSession.user_id == current_user.id,
            WorkoutSession.deleted_at.is_(None),
        )
        .options(*_session_options())
    )
    if start_date:
        stmt = stmt.where(WorkoutSession.date >= start_date)
    if end_date:
        stmt = stmt.where(WorkoutSession.date <= end_date)
    if routine_client_id:
        stmt = stmt.where(WorkoutSession.routine_client_id == routine_client_id)
    stmt = stmt.order_by(WorkoutSession.started_at.desc(), WorkoutSession.id.desc()).offset(offset).limit(limit)
    return [serialize_workout_session(r) for r in db.scalars(stmt).all()]


@router.get("/sessions/changes", response_model=SyncPullResponse[WorkoutSessionResponse])
def pull_workout_session_changes(
    since: Optional[datetime] = Query(None),
    include_deleted: bool = True,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return run_incremental_pull(
        db=db,
        model=WorkoutSession,
        user_id=current_user.id,
        serialize_fn=serialize_workout_session,
        since=since,
        include_deleted=include_deleted,
        limit=limit,
        offset=offset,
        query_options=_session_options(),
    )


@router.get("/sessions/{session_id}", response_model=WorkoutSessionResponse)
def get_workout_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.scalar(
        select(WorkoutSession)
        .where(
            WorkoutSession.id == session_id,
            WorkoutSession.user_id == current_user.id,
            WorkoutSession.deleted_at.is_(None),
        )
        .options(*_session_options())
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workout session not found.")
    return serialize_workout_session(row)


@router.put("/sessions/{session_id}", response_model=WorkoutSessionResponse)
def update_workout_session(
    session_id: int,
    payload: WorkoutSessionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.scalar(
        select(WorkoutSession)
        .where(
            WorkoutSession.id == session_id,
            WorkoutSession.user_id == current_user.id,
            WorkoutSession.deleted_at.is_(None),
        )
        .options(*_session_options())
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workout session not found.")

    old_keys = {ex.exercise_key for ex in row.exercises}
    now_naive = utc_now_naive()
    row.routine_client_id = payload.routine_client_id
    row.name = payload.name
    if payload.started_at is not None:
        row.started_at = to_naive_utc(payload.started_at) or row.started_at
    row.date = normalize_iso_date(payload.started_at or row.started_at, payload.date)
    row.duration_sec = payload.duration_sec
    row.hr_avg = payload.hr_avg
    row.hr_max = payload.hr_max
    row.sleep_hours = payload.sleep_hours
    row.energy_level = payload.energy_level
    row.rating_stars = payload.rating_stars
    row.strain = payload.strain
    row.is_deload = payload.is_deload
    row.route_json = json.dumps(payload.route) if payload.route is not None else None
    row.updated_at = now_naive

    row.exercises.clear()
    db.flush()
    new_keys = _populate_session_children(session=row, exercises_payload=payload.exercises)
    db.flush()
    if payload.recalculate_prs:
        _recompute_auto_prs(db, current_user.id, old_keys | new_keys, now_naive)
    db.commit()
    db.refresh(row)
    return serialize_workout_session(row)


@router.delete("/sessions/{session_id}")
def delete_workout_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.scalar(
        select(WorkoutSession)
        .where(
            WorkoutSession.id == session_id,
            WorkoutSession.user_id == current_user.id,
            WorkoutSession.deleted_at.is_(None),
        )
        .options(*_session_options())
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workout session not found.")

    ex_keys = {ex.exercise_key for ex in row.exercises}
    now_naive = utc_now_naive()
    row.deleted_at = now_naive
    row.updated_at = now_naive
    db.flush()
    _recompute_auto_prs(db, current_user.id, ex_keys, now_naive)
    db.commit()
    return {"message": "Workout session deleted.", "deleted_id": session_id, "client_id": row.client_id}


@router.post("/sessions/sync", response_model=SyncBatchResponse[WorkoutSessionResponse])
def sync_workout_sessions(
    payload: WorkoutSessionSyncRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    touched_keys: set[str] = set()

    def _create(
        item: WorkoutSessionSyncItem,
        upd: datetime,
        del_at: Optional[datetime],
    ) -> WorkoutSession:
        sess = WorkoutSession(
            user_id=current_user.id,
            client_id=item.client_id.strip(),
            routine_client_id=item.routine_client_id,
            name=item.name,
            started_at=to_naive_utc(item.started_at) or upd,
            date=normalize_iso_date(item.started_at or upd, item.date),
            duration_sec=item.duration_sec,
            hr_avg=item.hr_avg,
            hr_max=item.hr_max,
            sleep_hours=item.sleep_hours,
            energy_level=item.energy_level,
            rating_stars=item.rating_stars,
            strain=item.strain,
            is_deload=item.is_deload,
            route_json=json.dumps(item.route) if item.route is not None else None,
            created_at=upd,
            updated_at=upd,
            deleted_at=del_at,
        )
        touched_keys.update(_populate_session_children(session=sess, exercises_payload=item.exercises))
        return sess

    def _update(
        row: WorkoutSession,
        item: WorkoutSessionSyncItem,
        upd: datetime,
        del_at: Optional[datetime],
    ) -> None:
        touched_keys.update(ex.exercise_key for ex in row.exercises)
        row.routine_client_id = item.routine_client_id
        row.name = item.name
        if item.started_at is not None:
            row.started_at = to_naive_utc(item.started_at) or row.started_at
        row.date = normalize_iso_date(item.started_at or row.started_at, item.date)
        row.duration_sec = item.duration_sec
        row.hr_avg = item.hr_avg
        row.hr_max = item.hr_max
        row.sleep_hours = item.sleep_hours
        row.energy_level = item.energy_level
        row.rating_stars = item.rating_stars
        row.strain = item.strain
        row.is_deload = item.is_deload
        row.route_json = json.dumps(item.route) if item.route is not None else None
        row.updated_at = upd
        row.deleted_at = del_at
        row.exercises.clear()
        db.flush()
        touched_keys.update(_populate_session_children(session=row, exercises_payload=item.exercises))

    result = run_batch_sync(
        db=db,
        model=WorkoutSession,
        user_id=current_user.id,
        items=payload.items,
        create_fn=_create,
        update_fn=_update,
        serialize_fn=serialize_workout_session,
        query_options=_session_options(),
    )
    if payload.recalculate_prs and touched_keys:
        _recompute_auto_prs(db, current_user.id, touched_keys, utc_now_naive())
        db.commit()
    return result


# ---------------------------------------------------------------------------
# Workout Routines
# ---------------------------------------------------------------------------


@router.post("/routines", response_model=WorkoutRoutineResponse, status_code=status.HTTP_201_CREATED)
def create_workout_routine(
    payload: WorkoutRoutineCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cid = (payload.client_id or str(uuid.uuid4())).strip()
    existing = db.scalar(
        select(WorkoutRoutine).where(
            WorkoutRoutine.user_id == current_user.id,
            WorkoutRoutine.client_id == cid,
        )
    )
    if existing is not None:
        return serialize_routine(existing)
    now_naive = utc_now_naive()
    row = WorkoutRoutine(
        user_id=current_user.id,
        client_id=cid,
        name=payload.name.strip(),
        group_name=payload.group_name,
        color_hex=payload.color_hex,
        archived=payload.archived,
        config_json=json.dumps(payload.config),
        created_at=now_naive,
        updated_at=now_naive,
        deleted_at=None,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return serialize_routine(row)


@router.get("/routines", response_model=list[WorkoutRoutineResponse])
def list_workout_routines(
    include_archived: bool = True,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(WorkoutRoutine).where(
        WorkoutRoutine.user_id == current_user.id,
        WorkoutRoutine.deleted_at.is_(None),
    )
    if not include_archived:
        stmt = stmt.where(WorkoutRoutine.archived.is_(False))
    stmt = stmt.order_by(WorkoutRoutine.updated_at.desc(), WorkoutRoutine.id.desc())
    return [serialize_routine(r) for r in db.scalars(stmt).all()]


@router.put("/routines/{routine_id}", response_model=WorkoutRoutineResponse)
def update_workout_routine(
    routine_id: int,
    payload: WorkoutRoutineCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.scalar(
        select(WorkoutRoutine).where(
            WorkoutRoutine.id == routine_id,
            WorkoutRoutine.user_id == current_user.id,
            WorkoutRoutine.deleted_at.is_(None),
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workout routine not found.")
    row.name = payload.name.strip()
    row.group_name = payload.group_name
    row.color_hex = payload.color_hex
    row.archived = payload.archived
    row.config_json = json.dumps(payload.config)
    row.updated_at = utc_now_naive()
    db.commit()
    db.refresh(row)
    return serialize_routine(row)


@router.delete("/routines/{routine_id}")
def delete_workout_routine(
    routine_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.scalar(
        select(WorkoutRoutine).where(
            WorkoutRoutine.id == routine_id,
            WorkoutRoutine.user_id == current_user.id,
            WorkoutRoutine.deleted_at.is_(None),
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workout routine not found.")
    now_naive = utc_now_naive()
    row.deleted_at = now_naive
    row.updated_at = now_naive
    db.commit()
    return {"message": "Workout routine deleted.", "deleted_id": routine_id, "client_id": row.client_id}


@router.post("/routines/sync", response_model=SyncBatchResponse[WorkoutRoutineResponse])
def sync_workout_routines(
    payload: WorkoutRoutineSyncRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    def _create(
        item: WorkoutRoutineSyncItem,
        upd: datetime,
        del_at: Optional[datetime],
    ) -> WorkoutRoutine:
        return WorkoutRoutine(
            user_id=current_user.id,
            client_id=item.client_id.strip(),
            name=item.name.strip(),
            group_name=item.group_name,
            color_hex=item.color_hex,
            archived=item.archived,
            config_json=json.dumps(item.config),
            created_at=upd,
            updated_at=upd,
            deleted_at=del_at,
        )

    def _update(
        row: WorkoutRoutine,
        item: WorkoutRoutineSyncItem,
        upd: datetime,
        del_at: Optional[datetime],
    ) -> None:
        row.name = item.name.strip()
        row.group_name = item.group_name
        row.color_hex = item.color_hex
        row.archived = item.archived
        row.config_json = json.dumps(item.config)
        row.updated_at = upd
        row.deleted_at = del_at

    return run_batch_sync(
        db=db,
        model=WorkoutRoutine,
        user_id=current_user.id,
        items=payload.items,
        create_fn=_create,
        update_fn=_update,
        serialize_fn=serialize_routine,
    )


@router.get("/routines/changes", response_model=SyncPullResponse[WorkoutRoutineResponse])
def pull_workout_routine_changes(
    since: Optional[datetime] = Query(None),
    include_deleted: bool = True,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return run_incremental_pull(
        db=db,
        model=WorkoutRoutine,
        user_id=current_user.id,
        serialize_fn=serialize_routine,
        since=since,
        include_deleted=include_deleted,
        limit=limit,
        offset=offset,
    )


# ---------------------------------------------------------------------------
# Custom Exercises & Exercise History / Personal Records
# ---------------------------------------------------------------------------


@router.post(
    "/exercises/custom",
    response_model=CustomExerciseResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_custom_exercise(
    payload: CustomExerciseCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cid = (payload.client_id or str(uuid.uuid4())).strip()
    existing = db.scalar(
        select(CustomExercise).where(
            CustomExercise.user_id == current_user.id,
            CustomExercise.client_id == cid,
        )
    )
    if existing is not None:
        return serialize_custom_exercise(existing)
    now_naive = utc_now_naive()
    row = CustomExercise(
        user_id=current_user.id,
        client_id=cid,
        name=payload.name.strip(),
        primary_muscle=payload.primary_muscle.strip(),
        secondary_muscles_json=json.dumps(payload.secondary_muscles),
        equipment=payload.equipment,
        difficulty=payload.difficulty,
        mode=payload.mode,
        kind=payload.kind,
        steps_json=json.dumps(payload.steps),
        aliases_json=json.dumps(payload.aliases),
        art=payload.art,
        created_at=now_naive,
        updated_at=now_naive,
        deleted_at=None,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return serialize_custom_exercise(row)


@router.get("/exercises/custom", response_model=list[CustomExerciseResponse])
def list_custom_exercises(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(CustomExercise)
        .where(
            CustomExercise.user_id == current_user.id,
            CustomExercise.deleted_at.is_(None),
        )
        .order_by(CustomExercise.name.asc())
    ).all()
    return [serialize_custom_exercise(r) for r in rows]


@router.delete("/exercises/custom/{exercise_id}")
def delete_custom_exercise(
    exercise_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.scalar(
        select(CustomExercise).where(
            CustomExercise.id == exercise_id,
            CustomExercise.user_id == current_user.id,
            CustomExercise.deleted_at.is_(None),
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Custom exercise not found.")
    now_naive = utc_now_naive()
    row.deleted_at = now_naive
    row.updated_at = now_naive
    db.commit()
    return {"message": "Custom exercise deleted.", "deleted_id": exercise_id}


@router.post("/exercises/custom/sync", response_model=SyncBatchResponse[CustomExerciseResponse])
def sync_custom_exercises(
    payload: CustomExerciseSyncRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    def _create(
        item: CustomExerciseSyncItem,
        upd: datetime,
        del_at: Optional[datetime],
    ) -> CustomExercise:
        return CustomExercise(
            user_id=current_user.id,
            client_id=item.client_id.strip(),
            name=item.name.strip(),
            primary_muscle=item.primary_muscle.strip(),
            secondary_muscles_json=json.dumps(item.secondary_muscles),
            equipment=item.equipment,
            difficulty=item.difficulty,
            mode=item.mode,
            kind=item.kind,
            steps_json=json.dumps(item.steps),
            aliases_json=json.dumps(item.aliases),
            art=item.art,
            created_at=upd,
            updated_at=upd,
            deleted_at=del_at,
        )

    def _update(
        row: CustomExercise,
        item: CustomExerciseSyncItem,
        upd: datetime,
        del_at: Optional[datetime],
    ) -> None:
        row.name = item.name.strip()
        row.primary_muscle = item.primary_muscle.strip()
        row.secondary_muscles_json = json.dumps(item.secondary_muscles)
        row.equipment = item.equipment
        row.difficulty = item.difficulty
        row.mode = item.mode
        row.kind = item.kind
        row.steps_json = json.dumps(item.steps)
        row.aliases_json = json.dumps(item.aliases)
        row.art = item.art
        row.updated_at = upd
        row.deleted_at = del_at

    return run_batch_sync(
        db=db,
        model=CustomExercise,
        user_id=current_user.id,
        items=payload.items,
        create_fn=_create,
        update_fn=_update,
        serialize_fn=serialize_custom_exercise,
    )


@router.get("/exercises/custom/changes", response_model=SyncPullResponse[CustomExerciseResponse])
def pull_custom_exercise_changes(
    since: Optional[datetime] = Query(None),
    include_deleted: bool = True,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return run_incremental_pull(
        db=db,
        model=CustomExercise,
        user_id=current_user.id,
        serialize_fn=serialize_custom_exercise,
        since=since,
        include_deleted=include_deleted,
        limit=limit,
        offset=offset,
    )


@router.get("/exercises/{exercise_key}/history", response_model=list[ExerciseHistoryEntry])
def get_exercise_history(
    exercise_key: str,
    limit: int = Query(30, ge=1, le=200),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return historical logged sets and 1RM progression for one exercise scoped to current user."""
    rows = db.scalars(
        select(WorkoutExercise)
        .join(WorkoutSession, WorkoutSession.id == WorkoutExercise.session_id)
        .where(
            WorkoutSession.user_id == current_user.id,
            WorkoutSession.deleted_at.is_(None),
            WorkoutExercise.exercise_key == exercise_key.strip(),
        )
        .options(selectinload(WorkoutExercise.sets), selectinload(WorkoutExercise.session))
        .order_by(WorkoutSession.started_at.desc(), WorkoutSession.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()

    history: list[ExerciseHistoryEntry] = []
    for ex in rows:
        sess = ex.session
        best_weight = 0.0
        best_reps = 0
        best_1rm = 0.0
        volume = 0.0
        sets_out: list[WorkoutSetResponse] = []
        for s in sorted(ex.sets, key=lambda st: (st.set_index, st.id or 0)):
            if s.set_kind != "warmup":
                volume += s.weight_kg * s.reps
                one_rm = s.weight_kg * (1.0 + s.reps / 30.0) if (s.weight_kg > 0 and s.reps > 0) else 0.0
                if s.weight_kg > best_weight:
                    best_weight = s.weight_kg
                if s.reps > best_reps:
                    best_reps = s.reps
                if one_rm > best_1rm:
                    best_1rm = one_rm
            sets_out.append(
                WorkoutSetResponse(
                    id=s.id,
                    set_index=s.set_index,
                    reps=s.reps,
                    weight_kg=s.weight_kg,
                    set_kind=s.set_kind,
                    rpe=s.rpe,
                    duration_sec=s.duration_sec,
                    distance_km=s.distance_km,
                    note=s.note,
                    left_reps=s.left_reps,
                    right_reps=s.right_reps,
                )
            )
        history.append(
            ExerciseHistoryEntry(
                session_client_id=sess.client_id,
                session_name=sess.name,
                date=sess.date,
                started_at=to_aware_utc(sess.started_at) or datetime.now(timezone.utc),
                exercise_key=ex.exercise_key,
                exercise_name=ex.exercise_name,
                best_weight_kg=round(best_weight, 2),
                best_reps=best_reps,
                best_one_rm_kg=round(best_1rm, 2),
                total_volume_kg=round(volume, 2),
                sets=sets_out,
            )
        )
    return history


@router.get("/prs", response_model=list[PersonalRecordResponse])
def list_personal_records(
    exercise_key: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(PersonalRecord).where(
        PersonalRecord.user_id == current_user.id,
        PersonalRecord.deleted_at.is_(None),
    )
    if exercise_key:
        stmt = stmt.where(PersonalRecord.exercise_key == exercise_key.strip())
    stmt = stmt.order_by(PersonalRecord.exercise_name.asc(), PersonalRecord.pr_kind.asc())
    return [serialize_pr(r) for r in db.scalars(stmt).all()]


@router.post("/prs/sync", response_model=SyncBatchResponse[PersonalRecordResponse])
def sync_personal_records(
    payload: PersonalRecordSyncRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    def _create(
        item: PersonalRecordSyncItem,
        upd: datetime,
        del_at: Optional[datetime],
    ) -> PersonalRecord:
        return PersonalRecord(
            user_id=current_user.id,
            client_id=item.client_id.strip(),
            exercise_key=item.exercise_key.strip(),
            exercise_name=item.exercise_name.strip(),
            pr_kind=item.pr_kind,
            best_value=item.best_value,
            one_rm_kg=item.one_rm_kg,
            achieved_at=to_naive_utc(item.achieved_at) or upd,
            source_session_client_id=item.source_session_client_id,
            created_at=upd,
            updated_at=upd,
            deleted_at=del_at,
        )

    def _update(
        row: PersonalRecord,
        item: PersonalRecordSyncItem,
        upd: datetime,
        del_at: Optional[datetime],
    ) -> None:
        row.exercise_key = item.exercise_key.strip()
        row.exercise_name = item.exercise_name.strip()
        row.pr_kind = item.pr_kind
        row.best_value = item.best_value
        row.one_rm_kg = item.one_rm_kg
        if item.achieved_at is not None:
            row.achieved_at = to_naive_utc(item.achieved_at) or row.achieved_at
        row.source_session_client_id = item.source_session_client_id
        row.updated_at = upd
        row.deleted_at = del_at

    return run_batch_sync(
        db=db,
        model=PersonalRecord,
        user_id=current_user.id,
        items=payload.items,
        create_fn=_create,
        update_fn=_update,
        serialize_fn=serialize_pr,
    )


@router.get("/prs/changes", response_model=SyncPullResponse[PersonalRecordResponse])
def pull_personal_record_changes(
    since: Optional[datetime] = Query(None),
    include_deleted: bool = True,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return run_incremental_pull(
        db=db,
        model=PersonalRecord,
        user_id=current_user.id,
        serialize_fn=serialize_pr,
        since=since,
        include_deleted=include_deleted,
        limit=limit,
        offset=offset,
    )
