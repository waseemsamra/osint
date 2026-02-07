from backend.app import db
from datetime import datetime

class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256))
    is_admin = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    api_key = db.Column(db.String(100), unique=True)
    search_limit = db.Column(db.Integer, default=100)
    searches_used = db.Column(db.Integer, default=0)
    
    sessions = db.relationship('SearchSession', backref='user', lazy=True)

    def __repr__(self):
        return f'<User {self.username}>'
