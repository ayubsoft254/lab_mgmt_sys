"""
Time-conflict rules for computer bookings and lab sessions.

Every place that creates or changes a booking/session time should go through
these helpers so the rules stay consistent. Each function returns a
human-readable error message when there is a conflict, or None when the slot
is free.

Two time ranges overlap when: existing.start < new.end AND existing.end > new.start.
Back-to-back slots (one ends exactly when the next starts) do not conflict.
"""

from django.utils import timezone


def _fmt(dt):
    return timezone.localtime(dt).strftime('%H:%M')


def _fmt_day(dt):
    return timezone.localtime(dt).strftime('%a %d %b, %H:%M')


def _user_name(user):
    return user.get_full_name() or user.username


def computer_booking_conflict(computer, start, end, student=None, exclude_booking_id=None):
    """
    Check whether `computer` can be booked from `start` to `end`.

    Blocks when:
      - the computer already has an active (pending or approved) booking that overlaps
      - the lab has an active (pending or approved) lab session that overlaps
      - the same student already has another active booking that overlaps
    """
    from .models import ComputerBooking, LabSession

    if end <= start:
        return 'End time must be after start time.'

    active_bookings = ComputerBooking.objects.filter(
        is_cancelled=False,
        start_time__lt=end,
        end_time__gt=start,
    )
    if exclude_booking_id:
        active_bookings = active_bookings.exclude(pk=exclude_booking_id)

    clash = active_bookings.filter(computer=computer).order_by('start_time').first()
    if clash:
        return (
            f'Computer #{computer.computer_number} is already booked from '
            f'{_fmt(clash.start_time)} to {_fmt(clash.end_time)}. '
            'Please choose a different time or computer.'
        )

    session = LabSession.objects.filter(
        lab=computer.lab,
        is_cancelled=False,
        start_time__lt=end,
        end_time__gt=start,
    ).order_by('start_time').first()
    if session:
        state = 'reserved' if session.is_approved else 'requested'
        return (
            f'The lab is {state} for the session "{session.title}" from '
            f'{_fmt(session.start_time)} to {_fmt(session.end_time)}. '
            'Please choose a different time.'
        )

    if student is not None:
        own = active_bookings.filter(student=student).select_related('computer').order_by('start_time').first()
        if own:
            return (
                f'You already have a booking for {own.computer} from '
                f'{_fmt(own.start_time)} to {_fmt(own.end_time)}. '
                'You can only book one computer at a time.'
            )

    return None


def lab_session_conflict(lab, start, end, lecturer=None, exclude_session_id=None):
    """
    Check whether `lab` can host a session from `start` to `end`.

    Blocks when:
      - the lab already has an active (pending or approved) session that overlaps
      - a pending recurring schedule for this lab has an occurrence that overlaps
      - the same lecturer already has another active session (any lab) that overlaps
    """
    from .models import LabSession, RecurringSession

    if end <= start:
        return 'End time must be after start time.'

    active_sessions = LabSession.objects.filter(
        is_cancelled=False,
        start_time__lt=end,
        end_time__gt=start,
    )
    if exclude_session_id:
        active_sessions = active_sessions.exclude(pk=exclude_session_id)

    clash = active_sessions.filter(lab=lab).order_by('start_time').first()
    if clash:
        state = 'scheduled' if clash.is_approved else 'requested (pending approval)'
        return (
            f'{lab.name} already has the session "{clash.title}" {state} from '
            f'{_fmt(clash.start_time)} to {_fmt(clash.end_time)}. '
            'Please choose a different time.'
        )

    # Approved recurring schedules already exist as LabSessions; pending ones don't yet.
    local_start = timezone.localtime(start)
    local_end = timezone.localtime(end)
    pending_schedules = RecurringSession.objects.filter(
        lab=lab,
        is_approved=False,
        start_date__lte=local_end.date(),
        end_date__gte=local_start.date(),
    )
    for schedule in pending_schedules:
        for occ_start, occ_end in schedule.occurrence_slots():
            if occ_start < end and occ_end > start:
                return (
                    f'{lab.name} has a pending recurring session "{schedule.title}" on '
                    f'{_fmt_day(occ_start)} - {_fmt(occ_end)}. Please choose a different time.'
                )

    if lecturer is not None:
        own = active_sessions.filter(lecturer=lecturer).select_related('lab').order_by('start_time').first()
        if own:
            return (
                f'You already have the session "{own.title}" in {own.lab.name} from '
                f'{_fmt(own.start_time)} to {_fmt(own.end_time)}.'
            )

    return None


def recurring_session_conflicts(schedule, exclude_schedule_id=None, limit=5):
    """
    Check every occurrence of an unsaved/pending RecurringSession.

    Returns a list of error messages (at most `limit`), empty when there are no conflicts.
    """
    from .models import RecurringSession

    errors = []
    other_pending = list(
        RecurringSession.objects.filter(
            lab=schedule.lab,
            is_approved=False,
            start_date__lte=schedule.end_date,
            end_date__gte=schedule.start_date,
            start_time__lt=schedule.end_time,
            end_time__gt=schedule.start_time,
        ).exclude(pk=exclude_schedule_id)
    )
    other_slots = [(s, s.occurrence_slots()) for s in other_pending]

    for start, end in schedule.occurrence_slots():
        # Existing single sessions (pending or approved), and the lecturer's own sessions elsewhere.
        # Pending schedules are checked below against this schedule's slots instead.
        message = _session_only_conflict(schedule.lab, start, end, schedule.lecturer)
        if not message:
            for other, slots in other_slots:
                if any(o_start < end and o_end > start for o_start, o_end in slots):
                    message = (
                        f'{_fmt_day(start)}: overlaps the pending recurring session "{other.title}".'
                    )
                    break
        else:
            message = f'{_fmt_day(start)}: {message}'

        if message:
            errors.append(message)
            if len(errors) >= limit:
                break

    return errors


def _session_only_conflict(lab, start, end, lecturer):
    from .models import LabSession

    active = LabSession.objects.filter(is_cancelled=False, start_time__lt=end, end_time__gt=start)
    clash = active.filter(lab=lab).first()
    if clash:
        return f'"{clash.title}" is already booked in {lab.name} until {_fmt(clash.end_time)}.'
    if lecturer is not None:
        own = active.filter(lecturer=lecturer).select_related('lab').first()
        if own:
            return f'you already have "{own.title}" in {own.lab.name} at this time.'
    return None
