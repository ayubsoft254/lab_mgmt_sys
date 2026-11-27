"""
Email utilities for booking and session notifications.
Handles sending automated emails for booking/session approvals and rejections.
"""

from django.core.mail import send_mail, EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from django.conf import settings
from django.utils import timezone
from django.urls import reverse
import logging

logger = logging.getLogger(__name__)


def send_booking_approval_email(booking):
    """
    Send email to student when their booking is approved.
    Prevents duplicate emails by checking the approval_email_sent flag.
    
    Args:
        booking: ComputerBooking instance
    """
    # Prevent duplicate emails
    if booking.approval_email_sent:
        logger.info(f"Approval email already sent for booking {booking.id}, skipping")
        return True
    
    try:
        subject = f"Your Computer Booking Has Been Approved - {booking.computer}"
        
        # Generate booking history URL
        booking_url = f"{settings.BASE_URL}/profile/booking-history/" if settings.BASE_URL else "#"
        
        # Prepare context for the email template
        context = {
            'student_name': booking.student.get_full_name(),
            'computer': booking.computer,
            'lab': booking.computer.lab.name,
            'start_time': booking.start_time.strftime('%B %d, %Y at %I:%M %p'),
            'end_time': booking.end_time.strftime('%I:%M %p'),
            'booking_code': booking.booking_code,
            'purpose': booking.purpose or 'Not specified',
            'booking_url': booking_url,
        }
        
        # Render HTML and text versions
        html_message = render_to_string('emails/booking_approved.html', context)
        text_message = render_to_string('emails/booking_approved.txt', context)
        
        # Create email
        email = EmailMultiAlternatives(
            subject=subject,
            body=text_message,
            from_email=settings.EMAIL_HOST_USER,
            to=[booking.student.email]
        )
        email.attach_alternative(html_message, "text/html")
        email.send(fail_silently=False)
        
        # Mark email as sent
        booking.approval_email_sent = True
        booking.save(update_fields=['approval_email_sent'])
        
        logger.info(f"Booking approval email sent to {booking.student.email} for booking {booking.id}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to send booking approval email: {str(e)}")
        return False


def send_booking_rejection_email(booking, rejection_reason=""):
    """
    Send email to student when their booking is rejected.
    Prevents duplicate emails by checking the rejection_email_sent flag.
    
    Args:
        booking: ComputerBooking instance
        rejection_reason: Optional reason for rejection
    """
    # Prevent duplicate emails
    if booking.rejection_email_sent:
        logger.info(f"Rejection email already sent for booking {booking.id}, skipping")
        return True
    
    try:
        subject = f"Your Computer Booking Has Been Rejected - {booking.computer}"
        
        # Generate support URL
        support_url = f"{settings.BASE_URL}/support/" if settings.BASE_URL else "#"
        
        context = {
            'student_name': booking.student.get_full_name(),
            'computer': booking.computer,
            'lab': booking.computer.lab.name,
            'start_time': booking.start_time.strftime('%B %d, %Y at %I:%M %p'),
            'end_time': booking.end_time.strftime('%I:%M %p'),
            'rejection_reason': rejection_reason or 'Booking request could not be accommodated.',
            'support_url': support_url,
        }
        
        html_message = render_to_string('emails/booking_rejected.html', context)
        text_message = render_to_string('emails/booking_rejected.txt', context)
        
        email = EmailMultiAlternatives(
            subject=subject,
            body=text_message,
            from_email=settings.EMAIL_HOST_USER,
            to=[booking.student.email]
        )
        email.attach_alternative(html_message, "text/html")
        email.send(fail_silently=False)
        
        # Mark email as sent
        booking.rejection_email_sent = True
        booking.save(update_fields=['rejection_email_sent'])
        
        logger.info(f"Booking rejection email sent to {booking.student.email} for booking {booking.id}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to send booking rejection email: {str(e)}")
        return False


def send_session_approval_email(session):
    """
    Send email to lecturer when their lab session is approved.
    Prevents duplicate emails by checking the approval_email_sent flag.
    
    Args:
        session: LabSession instance
    """
    # Prevent duplicate emails
    if session.approval_email_sent:
        logger.info(f"Approval email already sent for session {session.id}, skipping")
        return True
    
    try:
        subject = f"Your Lab Session Has Been Approved - {session.title}"
        
        # Generate recurring sessions list URL
        sessions_url = f"{settings.BASE_URL}/recurring/sessions/" if settings.BASE_URL else "#"
        
        context = {
            'lecturer_name': session.lecturer.get_full_name(),
            'session_title': session.title,
            'lab': session.lab.name,
            'start_time': session.start_time.strftime('%B %d, %Y at %I:%M %p'),
            'end_time': session.end_time.strftime('%I:%M %p'),
            'student_count': session.attending_students.count(),
            'session_url': sessions_url,
        }
        
        html_message = render_to_string('emails/session_approved.html', context)
        text_message = render_to_string('emails/session_approved.txt', context)
        
        email = EmailMultiAlternatives(
            subject=subject,
            body=text_message,
            from_email=settings.EMAIL_HOST_USER,
            to=[session.lecturer.email]
        )
        email.attach_alternative(html_message, "text/html")
        email.send(fail_silently=False)
        
        # Mark email as sent
        session.approval_email_sent = True
        session.save(update_fields=['approval_email_sent'])
        
        logger.info(f"Session approval email sent to {session.lecturer.email} for session {session.id}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to send session approval email: {str(e)}")
        return False


def send_session_rejection_email(session, rejection_reason=""):
    """
    Send email to lecturer when their lab session is rejected.
    Prevents duplicate emails by checking the rejection_email_sent flag.
    
    Args:
        session: LabSession instance
        rejection_reason: Optional reason for rejection
    """
    # Prevent duplicate emails
    if session.rejection_email_sent:
        logger.info(f"Rejection email already sent for session {session.id}, skipping")
        return True
    
    try:
        subject = f"Your Lab Session Has Been Rejected - {session.title}"
        
        # Generate support URL
        support_url = f"{settings.BASE_URL}/support/" if settings.BASE_URL else "#"
        
        context = {
            'lecturer_name': session.lecturer.get_full_name(),
            'session_title': session.title,
            'lab': session.lab.name,
            'start_time': session.start_time.strftime('%B %d, %Y at %I:%M %p'),
            'end_time': session.end_time.strftime('%I:%M %p'),
            'rejection_reason': rejection_reason or 'Session request could not be accommodated.',
            'support_url': support_url,
        }
        
        html_message = render_to_string('emails/session_rejected.html', context)
        text_message = render_to_string('emails/session_rejected.txt', context)
        
        email = EmailMultiAlternatives(
            subject=subject,
            body=text_message,
            from_email=settings.EMAIL_HOST_USER,
            to=[session.lecturer.email]
        )
        email.attach_alternative(html_message, "text/html")
        email.send(fail_silently=False)
        
        # Mark email as sent
        session.rejection_email_sent = True
        session.save(update_fields=['rejection_email_sent'])
        
        logger.info(f"Session rejection email sent to {session.lecturer.email} for session {session.id}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to send session rejection email: {str(e)}")
        return False


def send_booking_cancellation_email(booking, cancelled_by=None, reason=""):
    """
    Send email to student when their booking is cancelled.
    Prevents duplicate emails by checking the cancellation_email_sent flag.
    
    Args:
        booking: ComputerBooking instance
        cancelled_by: String indicating who cancelled (admin or user)
        reason: Optional cancellation reason
    """
    # Prevent duplicate emails
    if booking.cancellation_email_sent:
        logger.info(f"Cancellation email already sent for booking {booking.id}, skipping")
        return True
    
    try:
        subject = f"Your Computer Booking Has Been Cancelled - {booking.computer}"
        
        # Generate support URL
        support_url = f"{settings.BASE_URL}/support/" if settings.BASE_URL else "#"
        
        context = {
            'student_name': booking.student.get_full_name(),
            'computer': booking.computer,
            'lab': booking.computer.lab.name,
            'start_time': booking.start_time.strftime('%B %d, %Y at %I:%M %p'),
            'end_time': booking.end_time.strftime('%I:%M %p'),
            'cancelled_by': cancelled_by or 'Administrator',
            'cancellation_reason': reason or 'No reason provided.',
            'support_url': support_url,
        }
        
        html_message = render_to_string('emails/booking_cancelled.html', context)
        text_message = render_to_string('emails/booking_cancelled.txt', context)
        
        email = EmailMultiAlternatives(
            subject=subject,
            body=text_message,
            from_email=settings.EMAIL_HOST_USER,
            to=[booking.student.email]
        )
        email.attach_alternative(html_message, "text/html")
        email.send(fail_silently=False)
        
        # Mark email as sent
        booking.cancellation_email_sent = True
        booking.save(update_fields=['cancellation_email_sent'])
        
        logger.info(f"Booking cancellation email sent to {booking.student.email} for booking {booking.id}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to send booking cancellation email: {str(e)}")
        return False


def send_session_cancellation_email(session, cancelled_by=None, reason=""):
    """
    Send email to lecturer when their session is cancelled.
    Prevents duplicate emails by checking the cancellation_email_sent flag.
    
    Args:
        session: LabSession instance
        cancelled_by: String indicating who cancelled
        reason: Optional cancellation reason
    """
    # Prevent duplicate emails
    if session.cancellation_email_sent:
        logger.info(f"Cancellation email already sent for session {session.id}, skipping")
        return True
    
    try:
        subject = f"Your Lab Session Has Been Cancelled - {session.title}"
        
        # Generate support URL
        support_url = f"{settings.BASE_URL}/support/" if settings.BASE_URL else "#"
        
        context = {
            'lecturer_name': session.lecturer.get_full_name(),
            'session_title': session.title,
            'lab': session.lab.name,
            'start_time': session.start_time.strftime('%B %d, %Y at %I:%M %p'),
            'end_time': session.end_time.strftime('%I:%M %p'),
            'cancelled_by': cancelled_by or 'Administrator',
            'cancellation_reason': reason or 'No reason provided.',
            'support_url': support_url,
        }
        
        html_message = render_to_string('emails/session_cancelled.html', context)
        text_message = render_to_string('emails/session_cancelled.txt', context)
        
        email = EmailMultiAlternatives(
            subject=subject,
            body=text_message,
            from_email=settings.EMAIL_HOST_USER,
            to=[session.lecturer.email]
        )
        email.attach_alternative(html_message, "text/html")
        email.send(fail_silently=False)
        
        # Mark email as sent
        session.cancellation_email_sent = True
        session.save(update_fields=['cancellation_email_sent'])
        
        logger.info(f"Session cancellation email sent to {session.lecturer.email} for session {session.id}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to send session cancellation email: {str(e)}")
        return False


def send_system_maintenance_notification():
    """
    Send system maintenance completion notification to all active users.
    Notifies students and lecturers that the system is now fully operational.
    """
    try:
        from django.contrib.auth import get_user_model
        User = get_user_model()
        
        # Get all active users (students and lecturers)
        active_users = User.objects.filter(
            is_active=True,
            email__isnull=False
        ).exclude(email='')
        
        if not active_users.exists():
            logger.warning("No active users found to send maintenance notification")
            return False
        
        subject = "System Maintenance Complete - Lab Management System Now Fully Active"
        
        context = {
            'support_email': 'ictlabs@ttu.ac.ke',
            'support_phone': '+254113364472',
            'system_name': 'Lab Management System',
        }
        
        html_message = render_to_string('emails/system_maintenance_notification.html', context)
        text_message = render_to_string('emails/system_maintenance_notification.txt', context)
        
        # Send email to all active users
        for user in active_users:
            try:
                email = EmailMultiAlternatives(
                    subject=subject,
                    body=text_message,
                    from_email=settings.EMAIL_HOST_USER,
                    to=[user.email]
                )
                email.attach_alternative(html_message, "text/html")
                email.send(fail_silently=False)
                logger.info(f"System maintenance notification sent to {user.email}")
            except Exception as e:
                logger.error(f"Failed to send maintenance notification to {user.email}: {str(e)}")
                continue
        
        logger.info(f"System maintenance notification sent to {active_users.count()} users")
        return True
        
    except Exception as e:
        logger.error(f"Failed to send system maintenance notification: {str(e)}")
        return False


# ---------------------------------------------------------------------------
# Admin notifications for new booking requests
# ---------------------------------------------------------------------------

def _get_admin_recipients(lab=None):
    """
    Collect the email addresses of admins who should hear about a new request.

    - Super admins always receive it.
    - Lab admins receive it if they manage the lab (or manage no specific labs,
      i.e. they are general admins).
    - settings.ADMIN_USER_EMAIL is always included when configured.
    """
    from django.contrib.auth import get_user_model
    from django.db.models import Q
    User = get_user_model()

    admins = (
        User.objects.filter(Q(is_admin=True) | Q(is_super_admin=True), is_active=True)
        .exclude(email__isnull=True)
        .exclude(email='')
        .prefetch_related('managed_labs')
        .distinct()
    )

    recipients = set()
    for admin in admins:
        if admin.is_super_admin or lab is None:
            recipients.add(admin.email.lower())
            continue
        managed_ids = {l.id for l in admin.managed_labs.all()}
        if not managed_ids or lab.id in managed_ids:
            recipients.add(admin.email.lower())

    fallback = getattr(settings, 'ADMIN_USER_EMAIL', None)
    if fallback:
        recipients.add(fallback.lower())

    return sorted(recipients)


def _build_new_request_email(kind, obj):
    """Return (subject, context, lab) for a newly created booking/session request."""
    base_url = (settings.BASE_URL or '').rstrip('/')
    dashboard_url = f"{base_url}/Dashboard/" if base_url else "#"
    local = timezone.localtime

    if kind == 'computer_booking':
        requester = obj.student
        lab = obj.computer.lab
        subject = f"New Computer Booking Request - {obj.computer}"
        details = [
            ('Lab', f"{lab.name} ({lab.location})"),
            ('Computer', f"#{obj.computer.computer_number}"),
            ('Date', local(obj.start_time).strftime('%A, %B %d, %Y')),
            ('Time', f"{local(obj.start_time).strftime('%I:%M %p')} - {local(obj.end_time).strftime('%I:%M %p')}"),
            ('Purpose', obj.purpose or 'Not specified'),
        ]
        headline = 'New computer booking request'
    elif kind == 'lab_session':
        requester = obj.lecturer
        lab = obj.lab
        subject = f"New Lab Session Request - {obj.title}"
        details = [
            ('Session', obj.title),
            ('Lab', f"{lab.name} ({lab.location})"),
            ('Date', local(obj.start_time).strftime('%A, %B %d, %Y')),
            ('Time', f"{local(obj.start_time).strftime('%I:%M %p')} - {local(obj.end_time).strftime('%I:%M %p')}"),
            ('Description', obj.description or 'Not provided'),
        ]
        headline = 'New lab session request'
    elif kind == 'recurring_session':
        requester = obj.lecturer
        lab = obj.lab
        subject = f"New Recurring Session Request - {obj.title}"
        details = [
            ('Session', obj.title),
            ('Lab', f"{lab.name} ({lab.location})"),
            ('Repeats', obj.get_recurrence_type_display()),
            ('Period', f"{obj.start_date.strftime('%B %d, %Y')} - {obj.end_date.strftime('%B %d, %Y')}"),
            ('Time', f"{obj.start_time.strftime('%I:%M %p')} - {obj.end_time.strftime('%I:%M %p')}"),
        ]
        headline = 'New recurring session request'
    else:
        raise ValueError(f"Unknown booking kind: {kind}")

    requester_name = requester.get_full_name() or requester.username
    context = {
        'headline': headline,
        'requester_name': requester_name,
        'requester_email': requester.email,
        'requester_role': 'Student' if kind == 'computer_booking' else 'Lecturer',
        'details': details,
        'submitted_at': local(obj.created_at).strftime('%B %d, %Y at %I:%M %p') if obj.created_at else '',
        'dashboard_url': dashboard_url,
    }
    return subject, context, lab


def _send_new_request_admin_email(kind, obj_id):
    """Worker: load the object fresh and email the relevant admins."""
    from .models import ComputerBooking, LabSession, RecurringSession

    model = {
        'computer_booking': ComputerBooking,
        'lab_session': LabSession,
        'recurring_session': RecurringSession,
    }[kind]

    try:
        obj = model.objects.get(pk=obj_id)
        subject, context, lab = _build_new_request_email(kind, obj)
        recipients = _get_admin_recipients(lab)
        if not recipients:
            logger.warning(f"No admin recipients for new {kind} {obj_id}; skipping email")
            return False

        html_message = render_to_string('emails/admin_new_booking.html', context)
        text_message = render_to_string('emails/admin_new_booking.txt', context)

        email = EmailMultiAlternatives(
            subject=subject,
            body=text_message,
            from_email=settings.EMAIL_HOST_USER,
            to=[recipients[0]],
            bcc=recipients[1:],
            reply_to=[context['requester_email']] if context['requester_email'] else None,
        )
        email.attach_alternative(html_message, "text/html")
        email.send(fail_silently=False)
        logger.info(f"Admin notification for new {kind} {obj_id} sent to {len(recipients)} recipient(s)")
        return True
    except Exception as e:
        logger.error(f"Failed to send admin notification for new {kind} {obj_id}: {e}")
        return False
    finally:
        # This runs in its own thread, which owns its own DB connection.
        from django.db import connection
        connection.close()


def send_booking_cancellation_emails_async(booking_ids, cancelled_by=None, reason=""):
    """
    Email students whose bookings were cancelled, after the DB transaction
    commits, in a background thread (used when a lab session takes over a slot).
    """
    import threading
    from django.db import transaction

    booking_ids = list(booking_ids)

    def _run():
        from django.db import connection
        from .models import ComputerBooking
        try:
            for booking in ComputerBooking.objects.filter(pk__in=booking_ids).select_related('computer__lab', 'student'):
                send_booking_cancellation_email(booking, cancelled_by=cancelled_by, reason=reason)
        except Exception as e:
            logger.error(f"Failed to send booking cancellation emails: {e}")
        finally:
            connection.close()

    transaction.on_commit(lambda: threading.Thread(target=_run, daemon=True).start())


def notify_admins_new_request(kind, obj):
    """
    Email admins that a new booking/session request was submitted.

    Sending happens in a background thread after the DB transaction commits,
    so a slow SMTP server never delays the user's request.

    Args:
        kind: 'computer_booking', 'lab_session' or 'recurring_session'
        obj: the saved model instance
    """
    import threading
    from django.db import transaction

    obj_id = obj.pk

    def _dispatch():
        threading.Thread(
            target=_send_new_request_admin_email,
            args=(kind, obj_id),
            daemon=True,
        ).start()

    transaction.on_commit(_dispatch)
