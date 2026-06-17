from flask_mail import Message
from flask import current_app

def send_application_status_email(mail, student_email, student_name, job_title, status):
    """Send email notification when application status changes."""
    try:
        status_messages = {
            'accepted': f'🎉 Congratulations! Your application for "{job_title}" has been accepted.',
            'rejected': f'Your application for "{job_title}" was not successful this time.',
            'reviewed': f'Your application for "{job_title}" is currently under review.',
        }
        message_body = status_messages.get(status, f'Your application status for "{job_title}" has been updated to: {status}')
        
        msg = Message(
            subject=f'Application Update - {job_title}',
            recipients=[student_email],
            body=f"""Dear {student_name},

{message_body}

Log in to your dashboard for more details:
http://localhost:5000/student/dashboard

Best regards,
Smart Placement Team
"""
        )
        mail.send(msg)
        return True
    except Exception as e:
        current_app.logger.error(f"Email error: {e}")
        return False


def send_welcome_email(mail, email, name, role):
    """Send welcome email on registration."""
    try:
        msg = Message(
            subject='Welcome to Smart Placement System!',
            recipients=[email],
            body=f"""Dear {name},

Welcome to the Smart Internship & Placement Management System!

Your account has been successfully created as a {role}.

Get started by logging in at:
http://localhost:5000/auth/login

Best regards,
Smart Placement Team
"""
        )
        mail.send(msg)
        return True
    except Exception as e:
        current_app.logger.error(f"Welcome email error: {e}")
        return False


def send_job_approval_email(mail, company_email, company_name, job_title, approved=True):
    """Notify company when job posting is approved or rejected."""
    try:
        status = "approved" if approved else "rejected"
        msg = Message(
            subject=f'Job Posting {status.capitalize()} - {job_title}',
            recipients=[company_email],
            body=f"""Dear {company_name},

Your job posting "{job_title}" has been {status} by the administrator.

{"Students can now apply to your posting." if approved else "Please review our posting guidelines and resubmit."}

Login at: http://localhost:5000/company/dashboard

Best regards,
Smart Placement Team
"""
        )
        mail.send(msg)
        return True
    except Exception as e:
        current_app.logger.error(f"Job approval email error: {e}")
        return False
