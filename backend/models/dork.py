from backend.app import db
from datetime import datetime

class DorkQuery(db.Model):
    __tablename__ = 'dork_queries'
    
    id = db.Column(db.Integer, primary_key=True)
    query = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(100))
    description = db.Column(db.Text)
    tags = db.Column(db.JSON)  # Store as list of tags
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)
    risk_level = db.Column(db.String(20), default='low')  # low, medium, high
    
    results = db.relationship('DorkResult', backref='query', lazy=True)

class DorkResult(db.Model):
    __tablename__ = 'dork_results'
    
    id = db.Column(db.Integer, primary_key=True)
    query_id = db.Column(db.Integer, db.ForeignKey('dork_queries.id'))
    url = db.Column(db.Text, nullable=False)
    title = db.Column(db.String(500))
    description = db.Column(db.Text)
    found_at = db.Column(db.DateTime, default=datetime.utcnow)
    status_code = db.Column(db.Integer)
    content_type = db.Column(db.String(100))
    server = db.Column(db.String(200))
    ip_address = db.Column(db.String(45))
    country = db.Column(db.String(100))
    is_vulnerable = db.Column(db.Boolean, default=False)
    vulnerability_type = db.Column(db.String(100))
    confidence_score = db.Column(db.Float, default=0.0)
    screenshot_path = db.Column(db.String(500))
    
    # Metadata
    headers = db.Column(db.JSON)
    technologies = db.Column(db.JSON)  # List of detected technologies
    result_metadata = db.Column(db.JSON)

class SearchSession(db.Model):
    __tablename__ = 'search_sessions'
    
    id = db.Column(db.Integer, primary_key=True)
    session_name = db.Column(db.String(200))
    queries = db.Column(db.JSON)  # List of query IDs
    started_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)
    status = db.Column(db.String(50), default='running')  # running, completed, failed
    results_count = db.Column(db.Integer, default=0)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))

class Alert(db.Model):
    __tablename__ = 'alerts'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200))
    query_pattern = db.Column(db.Text)
    severity = db.Column(db.String(50))  # info, warning, critical
    triggered_count = db.Column(db.Integer, default=0)
    last_triggered = db.Column(db.DateTime)
    is_active = db.Column(db.Boolean, default=True)
    notification_email = db.Column(db.String(200))
    webhook_url = db.Column(db.Text)
