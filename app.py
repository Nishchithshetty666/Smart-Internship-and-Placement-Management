import os
import json
import uuid
from datetime import datetime, date
from flask import Flask, render_template, redirect, url_for, flash, request, jsonify, send_from_directory, abort
from extensions import db, login_manager, mail
from flask_login import UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from functools import wraps
from sqlalchemy.dialects.postgresql import UUID
from config import Config
from utils.resume_filter import filter_resumes_by_keywords, calculate_job_match_score

# ─────────────────────────────────────────────
# App Initialization
# ─────────────────────────────────────────────
app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)
login_manager.init_app(app)
login_manager.login_view = 'auth_login'
login_manager.login_message_category = 'info'
mail.init_app(app)

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

def gen_uuid():
    return str(uuid.uuid4())

# ─────────────────────────────────────────────
# Database Models (Supabase PostgreSQL + UUID)
# ─────────────────────────────────────────────

class Student(UserMixin, db.Model):
    __tablename__ = 'students'
    id = db.Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    full_name = db.Column(db.String(100))
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    phone = db.Column(db.String(15))
    college = db.Column(db.String(100))
    branch = db.Column(db.String(50))
    graduation_year = db.Column(db.Integer)
    resume = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    # extra fields for the app
    cgpa = db.Column(db.Float)
    profile_summary = db.Column(db.Text)
    linkedin = db.Column(db.String(200))
    github = db.Column(db.String(200))
    is_active = db.Column(db.Boolean, default=True)
    role = db.Column(db.String(20), default='student')

    applications = db.relationship('Application', backref='student', lazy=True)
    student_skills = db.relationship('StudentSkill', backref='student', lazy=True)

    # Alias for templates
    @property
    def name(self):
        return self.full_name or self.email

    @property
    def skills(self):
        return ', '.join([ss.skill.skill_name for ss in self.student_skills if ss.skill]) if self.student_skills else ''

    @property
    def resume_filename(self):
        return self.resume

    def set_password(self, pw):
        self.password = generate_password_hash(pw)

    def check_password(self, pw):
        return check_password_hash(self.password, pw)

    def get_id(self):
        return f"student_{self.id}"


class Company(UserMixin, db.Model):
    __tablename__ = 'companies'
    id = db.Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    company_name = db.Column(db.String(100))
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    website = db.Column(db.Text)
    description = db.Column(db.Text)
    approved = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    # extra fields
    phone = db.Column(db.String(20))
    industry = db.Column(db.String(100))
    company_size = db.Column(db.String(50))
    location = db.Column(db.String(200))
    is_active = db.Column(db.Boolean, default=True)
    role = db.Column(db.String(20), default='company')

    jobs = db.relationship('Job', backref='company', lazy=True)

    @property
    def name(self):
        return self.company_name or self.email

    @property
    def is_approved(self):
        return self.approved

    def set_password(self, pw):
        self.password = generate_password_hash(pw)

    def check_password(self, pw):
        return check_password_hash(self.password, pw)

    def get_id(self):
        return f"company_{self.id}"


class Admin(UserMixin, db.Model):
    __tablename__ = 'admins'
    id = db.Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    username = db.Column(db.String(50))
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default='admin')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def name(self):
        return self.username or self.email

    def set_password(self, pw):
        self.password = generate_password_hash(pw)

    def check_password(self, pw):
        return check_password_hash(self.password, pw)

    def get_id(self):
        return f"admin_{self.id}"


class Job(db.Model):
    __tablename__ = 'jobs'
    id = db.Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    title = db.Column(db.String(100))
    description = db.Column(db.Text)
    location = db.Column(db.String(100))
    salary = db.Column(db.String(50))
    job_type = db.Column(db.String(50))
    status = db.Column(db.String(20), default='pending')  # pending, approved, rejected
    company_id = db.Column(UUID(as_uuid=False), db.ForeignKey('companies.id', ondelete='CASCADE'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    # extra fields
    requirements = db.Column(db.Text)
    duration = db.Column(db.String(100))
    deadline = db.Column(db.Date)
    openings = db.Column(db.Integer, default=1)

    applications = db.relationship('Application', backref='job', lazy=True)
    job_skills = db.relationship('JobSkill', backref='job', lazy=True)

    @property
    def is_approved(self):
        return self.status == 'approved'

    @property
    def is_active(self):
        return self.status != 'rejected'

    @property
    def stipend_salary(self):
        return self.salary

    @property
    def skills_required(self):
        return ', '.join([js.skill.skill_name for js in self.job_skills if js.skill]) if self.job_skills else ''

    @property
    def application_count(self):
        return len(self.applications)

    @property
    def is_expired(self):
        if self.deadline:
            return date.today() > self.deadline
        return False


class Application(db.Model):
    __tablename__ = 'applications'
    id = db.Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    student_id = db.Column(UUID(as_uuid=False), db.ForeignKey('students.id', ondelete='CASCADE'))
    job_id = db.Column(UUID(as_uuid=False), db.ForeignKey('jobs.id', ondelete='CASCADE'))
    status = db.Column(db.String(50), default='Applied')
    applied_at = db.Column(db.DateTime, default=datetime.utcnow)
    # extra
    cover_letter = db.Column(db.Text)
    notes = db.Column(db.Text)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Skill(db.Model):
    __tablename__ = 'skills'
    id = db.Column(db.Integer, primary_key=True)
    skill_name = db.Column(db.String(50))


class StudentSkill(db.Model):
    __tablename__ = 'student_skills'
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(UUID(as_uuid=False), db.ForeignKey('students.id', ondelete='CASCADE'))
    skill_id = db.Column(db.Integer, db.ForeignKey('skills.id', ondelete='CASCADE'))
    skill = db.relationship('Skill', backref='student_skills')


class JobSkill(db.Model):
    __tablename__ = 'job_skills'
    id = db.Column(db.Integer, primary_key=True)
    job_id = db.Column(UUID(as_uuid=False), db.ForeignKey('jobs.id', ondelete='CASCADE'))
    skill_id = db.Column(db.Integer, db.ForeignKey('skills.id', ondelete='CASCADE'))
    skill = db.relationship('Skill', backref='job_skills')


class Notification(db.Model):
    __tablename__ = 'notifications'
    id = db.Column(db.Integer, primary_key=True)
    user_type = db.Column(db.String(20))
    user_id = db.Column(UUID(as_uuid=False))
    message = db.Column(db.Text)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class ActivityLog(db.Model):
    __tablename__ = 'activity_logs'
    id = db.Column(db.Integer, primary_key=True)
    user_type = db.Column(db.String(20))
    user_id = db.Column(UUID(as_uuid=False))
    action = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


# ─────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────

def log_activity(user_type, user_id, action):
    log = ActivityLog(user_type=user_type, user_id=user_id, action=action)
    db.session.add(log)
    db.session.commit()

def send_notification(user_type, user_id, message):
    n = Notification(user_type=user_type, user_id=user_id, message=message)
    db.session.add(n)
    db.session.commit()

def get_or_create_skill(skill_name):
    skill_name = skill_name.strip()
    skill = Skill.query.filter(db.func.lower(Skill.skill_name) == skill_name.lower()).first()
    if not skill:
        skill = Skill(skill_name=skill_name)
        db.session.add(skill)
        db.session.flush()
    return skill

def sync_student_skills(student, skills_csv):
    StudentSkill.query.filter_by(student_id=student.id).delete()
    if skills_csv:
        for s in skills_csv.split(','):
            s = s.strip()
            if s:
                skill = get_or_create_skill(s)
                db.session.add(StudentSkill(student_id=student.id, skill_id=skill.id))

def sync_job_skills(job, skills_csv):
    JobSkill.query.filter_by(job_id=job.id).delete()
    if skills_csv:
        for s in skills_csv.split(','):
            s = s.strip()
            if s:
                skill = get_or_create_skill(s)
                db.session.add(JobSkill(job_id=job.id, skill_id=skill.id))


# ─────────────────────────────────────────────
# Login Manager
# ─────────────────────────────────────────────

@login_manager.user_loader
def load_user(user_id):
    parts = user_id.split('_', 1)
    if len(parts) != 2:
        return None
    role, uid = parts
    if role == 'student':
        return db.session.get(Student, uid)
    elif role == 'company':
        return db.session.get(Company, uid)
    elif role == 'admin':
        return db.session.get(Admin, uid)
    return None


# ─────────────────────────────────────────────
# Decorators
# ─────────────────────────────────────────────

def student_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'student':
            flash('Access denied. Students only.', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated

def company_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'company':
            flash('Access denied. Companies only.', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            flash('Access denied. Admins only.', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']


# ─────────────────────────────────────────────
# Context
# ─────────────────────────────────────────────

@app.context_processor
def inject_globals():
    pending = 0
    try:
        pending = Job.query.filter_by(status='pending').count()
    except Exception:
        pass
    return {'now': datetime.utcnow(), 'pending_jobs_count': pending}


# ─────────────────────────────────────────────
# LANDING PAGE
# ─────────────────────────────────────────────

@app.route('/')
def index():
    approved_jobs = Job.query.filter_by(status='approved').order_by(Job.created_at.desc()).limit(6).all()
    approved_companies = Company.query.filter_by(approved=True, is_active=True).limit(8).all()
    stats = {
        'students': Student.query.filter_by(is_active=True).count(),
        'companies': Company.query.filter_by(approved=True).count(),
        'jobs': Job.query.filter_by(status='approved').count(),
        'applications': Application.query.count(),
    }
    return render_template('index.html', jobs=approved_jobs, companies=approved_companies, stats=stats)


@app.route('/jobs')
def jobs_list():
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '')
    job_type = request.args.get('type', '')
    location = request.args.get('location', '')

    query = Job.query.filter_by(status='approved')
    if search:
        query = query.filter(db.or_(Job.title.ilike(f'%{search}%'), Job.description.ilike(f'%{search}%')))
    if job_type:
        query = query.filter_by(job_type=job_type)
    if location:
        query = query.filter(Job.location.ilike(f'%{location}%'))

    jobs = query.order_by(Job.created_at.desc()).paginate(page=page, per_page=9, error_out=False)

    match_scores = {}
    if current_user.is_authenticated and current_user.role == 'student' and current_user.skills:
        for job in jobs.items:
            score = calculate_job_match_score(current_user.skills, job.skills_required or '')
            match_scores[job.id] = score

    return render_template('jobs_list.html', jobs=jobs, search=search, job_type=job_type, location=location, match_scores=match_scores)


@app.route('/jobs/<job_id>')
def job_detail(job_id):
    job = Job.query.get_or_404(job_id)
    if not job.is_approved:
        abort(404)
    already_applied = False
    match_score = 0
    if current_user.is_authenticated and current_user.role == 'student':
        already_applied = Application.query.filter_by(student_id=current_user.id, job_id=job_id).first() is not None
        match_score = calculate_job_match_score(current_user.skills or '', job.skills_required or '')
    similar_jobs = Job.query.filter_by(status='approved', job_type=job.job_type).filter(Job.id != job_id).limit(3).all()
    return render_template('job_detail.html', job=job, already_applied=already_applied, match_score=match_score, similar_jobs=similar_jobs)


# ─────────────────────────────────────────────
# AUTH
# ─────────────────────────────────────────────

@app.route('/auth/login', methods=['GET', 'POST'])
def auth_login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard_redirect'))
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        role = request.form.get('role', 'student')
        remember = request.form.get('remember') == 'on'

        user = None
        if role == 'student':
            user = Student.query.filter_by(email=email).first()
        elif role == 'company':
            user = Company.query.filter_by(email=email).first()
        elif role == 'admin':
            user = Admin.query.filter_by(email=email).first()

        if user and user.check_password(password):
            if hasattr(user, 'is_active') and not user.is_active:
                flash('Account deactivated. Contact support.', 'danger')
                return redirect(url_for('auth_login'))
            login_user(user, remember=remember)
            log_activity(role, user.id, f'{role.capitalize()} logged in')
            flash(f'Welcome back, {user.name}! 👋', 'success')
            return redirect(request.args.get('next') or url_for('dashboard_redirect'))
        else:
            flash('Invalid email or password.', 'danger')
    return render_template('auth/login.html')


@app.route('/auth/register/student', methods=['GET', 'POST'])
def auth_register_student():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard_redirect'))
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm = request.form.get('confirm_password', '')

        if not all([name, email, password]):
            flash('All required fields must be filled.', 'danger')
            return redirect(url_for('auth_register_student'))
        if password != confirm:
            flash('Passwords do not match.', 'danger')
            return redirect(url_for('auth_register_student'))
        if Student.query.filter_by(email=email).first():
            flash('Email already registered.', 'warning')
            return redirect(url_for('auth_login'))

        student = Student(full_name=name, email=email,
                          phone=request.form.get('phone'),
                          college=request.form.get('college'),
                          branch=request.form.get('degree'))
        student.set_password(password)
        db.session.add(student)
        db.session.commit()
        log_activity('student', student.id, 'Student registered')
        send_notification('student', student.id, 'Welcome to Smart Placement! Complete your profile.')
        login_user(student)
        flash(f'Welcome {name}! 🎉 Complete your profile.', 'success')
        return redirect(url_for('student_profile'))
    return render_template('auth/register_student.html')


@app.route('/auth/register/company', methods=['GET', 'POST'])
def auth_register_company():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard_redirect'))
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm = request.form.get('confirm_password', '')

        if not all([name, email, password]):
            flash('All required fields must be filled.', 'danger')
            return redirect(url_for('auth_register_company'))
        if password != confirm:
            flash('Passwords do not match.', 'danger')
            return redirect(url_for('auth_register_company'))
        if Company.query.filter_by(email=email).first():
            flash('Email already registered.', 'warning')
            return redirect(url_for('auth_login'))

        company = Company(company_name=name, email=email,
                          phone=request.form.get('phone'),
                          website=request.form.get('website'),
                          industry=request.form.get('industry'),
                          location=request.form.get('location'))
        company.set_password(password)
        db.session.add(company)
        db.session.commit()
        log_activity('company', company.id, 'Company registered')
        login_user(company)
        flash('Company registered! Awaiting admin approval.', 'info')
        return redirect(url_for('company_dashboard'))
    return render_template('auth/register_company.html')


@app.route('/auth/logout')
@login_required
def auth_logout():
    logout_user()
    flash('Logged out successfully.', 'info')
    return redirect(url_for('index'))


@app.route('/dashboard')
@login_required
def dashboard_redirect():
    if current_user.role == 'student':
        return redirect(url_for('student_dashboard'))
    elif current_user.role == 'company':
        return redirect(url_for('company_dashboard'))
    elif current_user.role == 'admin':
        return redirect(url_for('admin_dashboard'))
    return redirect(url_for('index'))


# ─────────────────────────────────────────────
# STUDENT ROUTES
# ─────────────────────────────────────────────

@app.route('/student/dashboard')
@login_required
@student_required
def student_dashboard():
    applications = Application.query.filter_by(student_id=current_user.id).order_by(Application.applied_at.desc()).all()
    stats = {
        'total': len(applications),
        'pending': sum(1 for a in applications if a.status in ('Applied', 'pending')),
        'reviewed': sum(1 for a in applications if a.status == 'reviewed'),
        'accepted': sum(1 for a in applications if a.status == 'accepted'),
        'rejected': sum(1 for a in applications if a.status == 'rejected'),
    }

    recommended_jobs = []
    if current_user.skills:
        all_jobs = Job.query.filter_by(status='approved').all()
        applied_ids = {a.job_id for a in applications}
        for job in all_jobs:
            if job.id not in applied_ids:
                score = calculate_job_match_score(current_user.skills, job.skills_required or '')
                if score > 30:
                    recommended_jobs.append((job, score))
        recommended_jobs.sort(key=lambda x: x[1], reverse=True)
        recommended_jobs = recommended_jobs[:4]

    return render_template('student/dashboard.html', applications=applications, stats=stats, recommended_jobs=recommended_jobs)


@app.route('/student/profile', methods=['GET', 'POST'])
@login_required
@student_required
def student_profile():
    if request.method == 'POST':
        current_user.full_name = request.form.get('name', current_user.full_name).strip()
        current_user.phone = request.form.get('phone', '').strip()
        current_user.college = request.form.get('college', '').strip()
        current_user.branch = request.form.get('degree', '').strip()
        current_user.graduation_year = request.form.get('graduation_year', type=int)
        current_user.cgpa = request.form.get('cgpa', type=float)
        current_user.profile_summary = request.form.get('profile_summary', '').strip()
        current_user.linkedin = request.form.get('linkedin', '').strip()
        current_user.github = request.form.get('github', '').strip()

        # Skills sync
        skills_csv = request.form.get('skills', '').strip()
        sync_student_skills(current_user, skills_csv)

        # Resume upload
        if 'resume' in request.files:
            file = request.files['resume']
            if file and file.filename and allowed_file(file.filename):
                filename = secure_filename(f"student_{current_user.id}_{file.filename}")
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                current_user.resume = filename

        db.session.commit()
        flash('Profile updated! ✅', 'success')
        return redirect(url_for('student_profile'))
    return render_template('student/profile.html')


@app.route('/student/apply/<job_id>', methods=['GET', 'POST'])
@login_required
@student_required
def student_apply(job_id):
    job = Job.query.get_or_404(job_id)
    if not job.is_approved:
        flash('Job not available.', 'warning')
        return redirect(url_for('jobs_list'))
    if job.is_expired:
        flash('Deadline has passed.', 'warning')
        return redirect(url_for('job_detail', job_id=job_id))

    existing = Application.query.filter_by(student_id=current_user.id, job_id=job_id).first()
    if existing:
        flash('Already applied.', 'info')
        return redirect(url_for('student_dashboard'))

    if request.method == 'POST':
        app_entry = Application(student_id=current_user.id, job_id=job_id,
                                cover_letter=request.form.get('cover_letter', '').strip())
        db.session.add(app_entry)
        db.session.commit()
        log_activity('student', current_user.id, f'Applied to {job.title}')
        send_notification('student', current_user.id, f'Application submitted for {job.title}')
        flash(f'Applied to "{job.title}"! 🎉', 'success')
        return redirect(url_for('student_dashboard'))

    match_score = calculate_job_match_score(current_user.skills or '', job.skills_required or '')
    return render_template('student/apply.html', job=job, match_score=match_score)


@app.route('/student/resume/<filename>')
@login_required
def download_resume(filename):
    if current_user.role == 'student' and current_user.resume != filename:
        abort(403)
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename, as_attachment=False)


# ─────────────────────────────────────────────
# COMPANY ROUTES
# ─────────────────────────────────────────────

@app.route('/company/dashboard')
@login_required
@company_required
def company_dashboard():
    jobs = Job.query.filter_by(company_id=current_user.id).order_by(Job.created_at.desc()).all()
    total_apps = sum(len(j.applications) for j in jobs)
    stats = {
        'total_jobs': len(jobs),
        'active_jobs': sum(1 for j in jobs if j.is_approved),
        'pending_jobs': sum(1 for j in jobs if j.status == 'pending'),
        'total_applications': total_apps,
    }
    recent_apps = Application.query.join(Job).filter(Job.company_id == current_user.id)\
        .order_by(Application.applied_at.desc()).limit(5).all()
    return render_template('company/dashboard.html', jobs=jobs, stats=stats, recent_apps=recent_apps)


@app.route('/company/post-job', methods=['GET', 'POST'])
@login_required
@company_required
def company_post_job():
    if request.method == 'POST':
        deadline_str = request.form.get('deadline')
        deadline = datetime.strptime(deadline_str, '%Y-%m-%d').date() if deadline_str else None

        job = Job(
            title=request.form.get('title', '').strip(),
            description=request.form.get('description', '').strip(),
            requirements=request.form.get('requirements', '').strip(),
            location=request.form.get('location', '').strip(),
            job_type=request.form.get('job_type', 'internship'),
            salary=request.form.get('stipend_salary', '').strip(),
            duration=request.form.get('duration', '').strip(),
            deadline=deadline,
            openings=request.form.get('openings', 1, type=int),
            company_id=current_user.id,
            status='pending',
        )
        db.session.add(job)
        db.session.flush()
        sync_job_skills(job, request.form.get('skills_required', ''))
        db.session.commit()
        log_activity('company', current_user.id, f'Posted job: {job.title}')
        flash('Job posted! Pending admin approval. ⏳', 'success')
        return redirect(url_for('company_dashboard'))
    return render_template('company/post_job.html')


@app.route('/company/job/<job_id>/applicants')
@login_required
@company_required
def company_applicants(job_id):
    job = Job.query.get_or_404(job_id)
    if job.company_id != current_user.id:
        abort(403)
    filter_keywords = request.args.get('keywords', '')
    applications = Application.query.filter_by(job_id=job_id).all()

    if filter_keywords:
        keywords_list = [k.strip() for k in filter_keywords.split(',')]
        filtered = filter_resumes_by_keywords(applications, keywords_list)
    else:
        filtered = [{'application': a, 'score': 0, 'matched_keywords': [], 'missing_keywords': []} for a in applications]
    return render_template('company/applicants.html', job=job, filtered_results=filtered, filter_keywords=filter_keywords)


@app.route('/company/application/<app_id>/update', methods=['POST'])
@login_required
@company_required
def company_update_application(app_id):
    application = Application.query.get_or_404(app_id)
    job = application.job
    if job.company_id != current_user.id:
        abort(403)
    new_status = request.form.get('status')
    notes = request.form.get('notes', '')
    if new_status in ['Applied', 'pending', 'reviewed', 'accepted', 'rejected']:
        application.status = new_status
        application.notes = notes
        application.updated_at = datetime.utcnow()
        db.session.commit()
        send_notification('student', application.student_id, f'Your application for {job.title} is now: {new_status}')
        try:
            from utils.email_utils import send_application_status_email
            send_application_status_email(mail, application.student.email, application.student.name, job.title, new_status)
        except Exception:
            pass
        flash(f'Status updated to "{new_status}". ✅', 'success')
    return redirect(url_for('company_applicants', job_id=job.id))


@app.route('/company/job/<job_id>/edit', methods=['GET', 'POST'])
@login_required
@company_required
def company_edit_job(job_id):
    job = Job.query.get_or_404(job_id)
    if job.company_id != current_user.id:
        abort(403)
    if request.method == 'POST':
        job.title = request.form.get('title', '').strip()
        job.description = request.form.get('description', '').strip()
        job.requirements = request.form.get('requirements', '').strip()
        job.location = request.form.get('location', '').strip()
        job.job_type = request.form.get('job_type', 'internship')
        job.salary = request.form.get('stipend_salary', '').strip()
        job.duration = request.form.get('duration', '').strip()
        job.openings = request.form.get('openings', 1, type=int)
        deadline_str = request.form.get('deadline')
        job.deadline = datetime.strptime(deadline_str, '%Y-%m-%d').date() if deadline_str else None
        job.status = 'pending'
        sync_job_skills(job, request.form.get('skills_required', ''))
        db.session.commit()
        flash('Job updated! Pending re-approval.', 'success')
        return redirect(url_for('company_dashboard'))
    return render_template('company/post_job.html', job=job)


@app.route('/company/profile', methods=['GET', 'POST'])
@login_required
@company_required
def company_profile():
    if request.method == 'POST':
        current_user.company_name = request.form.get('name', current_user.company_name).strip()
        current_user.phone = request.form.get('phone', '').strip()
        current_user.website = request.form.get('website', '').strip()
        current_user.industry = request.form.get('industry', '').strip()
        current_user.company_size = request.form.get('company_size', '').strip()
        current_user.location = request.form.get('location', '').strip()
        current_user.description = request.form.get('description', '').strip()
        db.session.commit()
        flash('Profile updated! ✅', 'success')
        return redirect(url_for('company_profile'))
    return render_template('company/profile.html')


# ─────────────────────────────────────────────
# ADMIN ROUTES
# ─────────────────────────────────────────────

@app.route('/admin/dashboard')
@login_required
@admin_required
def admin_dashboard():
    stats = {
        'students': Student.query.count(),
        'companies': Company.query.count(),
        'approved_companies': Company.query.filter_by(approved=True).count(),
        'jobs': Job.query.count(),
        'approved_jobs': Job.query.filter_by(status='approved').count(),
        'pending_jobs': Job.query.filter_by(status='pending').count(),
        'applications': Application.query.count(),
        'accepted': Application.query.filter_by(status='accepted').count(),
    }

    # Chart data
    try:
        apps_by_month = db.session.execute(db.text(
            "SELECT TO_CHAR(applied_at, 'YYYY-MM') as month, COUNT(*) as count "
            "FROM applications GROUP BY month ORDER BY month DESC LIMIT 6"
        )).fetchall()
        app_chart_data = {'labels': [r[0] for r in reversed(apps_by_month)], 'data': [r[1] for r in reversed(apps_by_month)]}
    except Exception:
        app_chart_data = {'labels': [], 'data': []}

    try:
        status_data = db.session.execute(db.text(
            "SELECT status, COUNT(*) as count FROM applications GROUP BY status"
        )).fetchall()
        status_chart = {'labels': [r[0] for r in status_data], 'data': [r[1] for r in status_data]}
    except Exception:
        status_chart = {'labels': [], 'data': []}

    recent_students = Student.query.order_by(Student.created_at.desc()).limit(5).all()
    pending_companies = Company.query.filter_by(approved=False).order_by(Company.created_at.desc()).all()
    pending_jobs = Job.query.filter_by(status='pending').order_by(Job.created_at.desc()).all()

    return render_template('admin/dashboard.html', stats=stats,
        app_chart_data=json.dumps(app_chart_data), status_chart=json.dumps(status_chart),
        recent_students=recent_students, pending_companies=pending_companies, pending_jobs=pending_jobs)


@app.route('/admin/students')
@login_required
@admin_required
def admin_students():
    search = request.args.get('search', '')
    query = Student.query
    if search:
        query = query.filter(db.or_(Student.full_name.ilike(f'%{search}%'), Student.email.ilike(f'%{search}%')))
    students = query.order_by(Student.created_at.desc()).all()
    return render_template('admin/students.html', students=students, search=search)


@app.route('/admin/student/<student_id>/toggle')
@login_required
@admin_required
def admin_toggle_student(student_id):
    student = Student.query.get_or_404(student_id)
    student.is_active = not student.is_active
    db.session.commit()
    flash(f'Student {student.name} {"activated" if student.is_active else "deactivated"}.', 'success')
    return redirect(url_for('admin_students'))


@app.route('/admin/companies')
@login_required
@admin_required
def admin_companies():
    search = request.args.get('search', '')
    query = Company.query
    if search:
        query = query.filter(db.or_(Company.company_name.ilike(f'%{search}%'), Company.email.ilike(f'%{search}%')))
    companies = query.order_by(Company.created_at.desc()).all()
    return render_template('admin/companies.html', companies=companies, search=search)


@app.route('/admin/company/<company_id>/approve')
@login_required
@admin_required
def admin_approve_company(company_id):
    company = Company.query.get_or_404(company_id)
    company.approved = True
    db.session.commit()
    send_notification('company', company.id, 'Your company has been approved!')
    flash(f'Company "{company.name}" approved! ✅', 'success')
    return redirect(url_for('admin_companies'))


@app.route('/admin/company/<company_id>/toggle')
@login_required
@admin_required
def admin_toggle_company(company_id):
    company = Company.query.get_or_404(company_id)
    company.is_active = not company.is_active
    db.session.commit()
    flash(f'Company {company.name} {"activated" if company.is_active else "deactivated"}.', 'success')
    return redirect(url_for('admin_companies'))


@app.route('/admin/jobs')
@login_required
@admin_required
def admin_jobs():
    pending_only = request.args.get('pending') == '1'
    query = Job.query
    if pending_only:
        query = query.filter_by(status='pending')
    jobs = query.order_by(Job.created_at.desc()).all()
    return render_template('admin/jobs.html', jobs=jobs, pending_only=pending_only)


@app.route('/admin/job/<job_id>/approve')
@login_required
@admin_required
def admin_approve_job(job_id):
    job = Job.query.get_or_404(job_id)
    job.status = 'approved'
    db.session.commit()
    send_notification('company', job.company_id, f'Your job "{job.title}" has been approved!')
    try:
        from utils.email_utils import send_job_approval_email
        send_job_approval_email(mail, job.company.email, job.company.name, job.title, True)
    except Exception:
        pass
    flash(f'Job "{job.title}" approved! ✅', 'success')
    return redirect(url_for('admin_jobs'))


@app.route('/admin/job/<job_id>/reject')
@login_required
@admin_required
def admin_reject_job(job_id):
    job = Job.query.get_or_404(job_id)
    job.status = 'rejected'
    db.session.commit()
    flash(f'Job "{job.title}" rejected.', 'warning')
    return redirect(url_for('admin_jobs'))


@app.route('/admin/applications')
@login_required
@admin_required
def admin_applications():
    status_filter = request.args.get('status', '')
    query = Application.query
    if status_filter:
        query = query.filter_by(status=status_filter)
    applications = query.order_by(Application.applied_at.desc()).all()
    return render_template('admin/applications.html', applications=applications, status_filter=status_filter)


@app.route('/admin/reports')
@login_required
@admin_required
def admin_reports():
    try:
        top_companies = db.session.execute(db.text(
            "SELECT c.company_name, COUNT(a.id) as app_count FROM companies c "
            "JOIN jobs j ON c.id = j.company_id "
            "JOIN applications a ON j.id = a.job_id "
            "GROUP BY c.id, c.company_name ORDER BY app_count DESC LIMIT 10"
        )).fetchall()
    except Exception:
        top_companies = []

    skill_counts = {}
    for js in JobSkill.query.join(Skill).all():
        s = js.skill.skill_name.lower()
        skill_counts[s] = skill_counts.get(s, 0) + 1
    top_skills = sorted(skill_counts.items(), key=lambda x: x[1], reverse=True)[:10]

    total_apps = Application.query.count()
    accepted_apps = Application.query.filter_by(status='accepted').count()
    placement_rate = round((accepted_apps / total_apps * 100) if total_apps else 0, 1)

    report_data = {
        'top_companies': [{'name': r[0], 'count': r[1]} for r in top_companies],
        'top_skills': [{'skill': s[0], 'count': s[1]} for s in top_skills],
        'placement_rate': placement_rate,
        'total_apps': total_apps,
        'accepted_apps': accepted_apps,
    }
    return render_template('admin/reports.html', report_data=report_data, report_json=json.dumps(report_data))


# ─────────────────────────────────────────────
# DB INIT
# ─────────────────────────────────────────────

def init_db():
    with app.app_context():
        # db.drop_all()  # Already dropped
        db.create_all()
        if not Admin.query.filter_by(email='admin@smartplacement.com').first():
            admin = Admin(username='System Admin', email='admin@smartplacement.com')
            admin.set_password('Admin@1234')
            db.session.add(admin)
            db.session.commit()
            print("✅ Default admin: admin@smartplacement.com / Admin@1234")


if __name__ == '__main__':
    init_db()
    app.run(debug=True, host='0.0.0.0', port=5000)
