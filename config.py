import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-this'
    raw_db_url = os.environ.get('DATABASE_URL') or \
        'postgresql+psycopg://postgres:password@localhost:5432/smart_placement_db'
    
    # Clean up connection string:
    # 1. Change 'postgres://' to 'postgresql://'
    if raw_db_url.startswith('postgres://'):
        raw_db_url = raw_db_url.replace('postgres://', 'postgresql://', 1)
    
    # 2. Add psycopg driver if missing
    if raw_db_url.startswith('postgresql://') and '+' not in raw_db_url.split('://')[0]:
        raw_db_url = raw_db_url.replace('postgresql://', 'postgresql+psycopg://', 1)
    
    # 3. Remove unrecognized 'supa' parameter
    if 'supa=' in raw_db_url:
        import re
        raw_db_url = re.sub(r'[?&]supa=[^&]+', '', raw_db_url)
        # Clean up any trailing/duplicate & or ? if needed
        if '?' not in raw_db_url and '&' in raw_db_url:
            raw_db_url = raw_db_url.replace('&', '?', 1)

    SQLALCHEMY_DATABASE_URI = raw_db_url
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_size': 5,
        'pool_recycle': 300,
        'pool_pre_ping': True,
        'connect_args': {'connect_timeout': 10},  # Add timeout
    }

    # File uploads
    UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'uploads', 'resumes')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024
    ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx'}

    # Mail settings
    MAIL_SERVER = os.environ.get('MAIL_SERVER', 'smtp.gmail.com')
    MAIL_PORT = int(os.environ.get('MAIL_PORT', 587))
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS', 'True').lower() == 'true'
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_USERNAME')
