from functools import wraps
from flask import request, jsonify
from config import Config

def require_api_key(f):
    """Decorator to require an API key for a route."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if request.headers.get('X-API-KEY') and request.headers.get('X-API-KEY') == Config.API_KEY:
            return f(*args, **kwargs)
        else:
            return jsonify({'error': 'API key required or invalid'}), 401
    return decorated_function
