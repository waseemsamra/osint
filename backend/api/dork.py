from flask import Blueprint, request, jsonify, send_file
from flask_jwt_extended import jwt_required, get_jwt_identity
from backend.services.dork_engine import GoogleDorkEngine
from backend.models.database import db, DorkQuery, DorkResult, SearchSession, User, Alert
import json
from datetime import datetime
import pandas as pd
from io import BytesIO
from . import api_bp

dork_engine = GoogleDorkEngine()

@api_bp.route('/search', methods=['POST'])
@jwt_required()
def search():
    """Execute a dork search"""
    data = request.json
    query = data.get('query')
    category = data.get('category', 'custom')
    max_results = data.get('max_results', 10)
    
    if not query:
        return jsonify({'error': 'Query is required'}), 400
    
    # Check user's search limit
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if user.searches_used >= user.search_limit:
        return jsonify({'error': 'Search limit reached'}), 429
    
    # Save the query
    dork_query = DorkQuery(
        query=query,
        category=category,
        description=data.get('description'),
        tags=data.get('tags', []),
        risk_level=data.get('risk_level', 'medium')
    )
    db.session.add(dork_query)
    
    # Create search session
    session = SearchSession(
        session_name=f"Search: {query[:50]}",
        queries=[dork_query.id],
        user_id=user_id,
        status='running'
    )
    db.session.add(session)
    
    # Update user's search count
    user.searches_used += 1
    
    try:
        # Execute search
        result = dork_engine.search_google(query, max_results)
        
        if result['success']:
            # Save results
            for res in result['results']:
                dork_result = DorkResult(
                    query_id=dork_query.id,
                    url=res['url'],
                    title=res.get('title', ''),
                    description=res.get('snippet', ''),
                    domain=res.get('domain', '')
                )
                db.session.add(dork_result)
            
            session.status = 'completed'
            session.results_count = len(result['results'])
            session.completed_at = datetime.utcnow()
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'session_id': session.id,
            'query_id': dork_query.id,
            'results': result['results'],
            'total_results': len(result['results']),
            'searches_used': user.searches_used,
            'search_limit': user.search_limit
        })
        
    except Exception as e:
        db.session.rollback()
        session.status = 'failed'
        db.session.commit()
        
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@api_bp.route('/batch-search', methods=['POST'])
@jwt_required()
def batch_search():
    """Execute multiple dork queries"""
    data = request.json
    queries = data.get('queries', [])
    category = data.get('category', 'batch')
    
    if not queries:
        return jsonify({'error': 'Queries are required'}), 400
    
    all_results = []
    saved_queries = []
    
    # Create search session
    session = SearchSession(
        session_name=f"Batch Search: {len(queries)} queries",
        user_id=get_jwt_identity(),
        status='running'
    )
    db.session.add(session)
    
    for query_text in queries:
        # Save each query
        dork_query = DorkQuery(
            query=query_text,
            category=category,
            tags=data.get('tags', [])
        )
        db.session.add(dork_query)
        saved_queries.append(dork_query)
        
        # Execute search
        result = dork_engine.search_google(query_text)
        
        if result['success']:
            # Save results
            for res in result['results']:
                dork_result = DorkResult(
                    query_id=dork_query.id,
                    url=res['url'],
                    title=res.get('title', ''),
                    description=res.get('snippet', '')
                )
                db.session.add(dork_result)
            
            all_results.append({
                'query': query_text,
                'results': result['results'],
                'count': len(result['results'])
            })
    
    # Update session
    total_results = sum(len(r['results']) for r in all_results)
    session.queries = [q.id for q in saved_queries]
    session.results_count = total_results
    session.status = 'completed'
    session.completed_at = datetime.utcnow()
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'session_id': session.id,
        'total_queries': len(queries),
        'total_results': total_results,
        'results': all_results
    })

@api_bp.route('/queries', methods=['GET'])
@jwt_required()
def get_queries():
    """Get all saved dork queries"""
    category = request.args.get('category')
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    
    query = DorkQuery.query
    
    if category:
        query = query.filter_by(category=category)
    
    if not get_jwt_identity():  # If not admin, only show active
        query = query.filter_by(is_active=True)
    
    queries = query.order_by(DorkQuery.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return jsonify({
        'queries': [{
            'id': q.id,
            'query': q.query,
            'category': q.category,
            'description': q.description,
            'tags': q.tags,
            'created_at': q.created_at.isoformat(),
            'risk_level': q.risk_level,
            'results_count': len(q.results)
        } for q in queries.items],
        'total': queries.total,
        'pages': queries.pages,
        'page': page
    })

@api_bp.route('/results/<int:query_id>', methods=['GET'])
@jwt_required()
def get_results(query_id):
    """Get results for a specific query"""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 50, type=int)
    vulnerable_only = request.args.get('vulnerable_only', 'false') == 'true'
    
    query = DorkResult.query.filter_by(query_id=query_id)
    
    if vulnerable_only:
        query = query.filter_by(is_vulnerable=True)
    
    results = query.order_by(DorkResult.found_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return jsonify({
        'results': [{
            'id': r.id,
            'url': r.url,
            'title': r.title,
            'description': r.description,
            'found_at': r.found_at.isoformat(),
            'is_vulnerable': r.is_vulnerable,
            'vulnerability_type': r.vulnerability_type,
            'confidence_score': r.confidence_score,
            'domain': r.domain if hasattr(r, 'domain') else None
        } for r in results.items],
        'total': results.total,
        'pages': results.pages,
        'page': page
    })

@api_bp.route('/sessions', methods=['GET'])
@jwt_required()
def get_sessions():
    """Get all search sessions"""
    user_id = get_jwt_identity()
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    
    user = User.query.get(user_id)
    
    if user.is_admin:
        query = SearchSession.query
    else:
        query = SearchSession.query.filter_by(user_id=user_id)
    
    sessions = query.order_by(SearchSession.started_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return jsonify({
        'sessions': [{
            'id': s.id,
            'session_name': s.session_name,
            'started_at': s.started_at.isoformat(),
            'completed_at': s.completed_at.isoformat() if s.completed_at else None,
            'status': s.status,
            'results_count': s.results_count,
            'user': s.user.username if s.user else 'Unknown'
        } for s in sessions.items],
        'total': sessions.total,
        'pages': sessions.pages,
        'page': page
    })

@api_bp.route('/export/<int:session_id>', methods=['GET'])
@jwt_required()
def export_results(session_id):
    """Export results to CSV or JSON"""
    format_type = request.args.get('format', 'csv')
    session = SearchSession.query.get_or_404(session_id)
    
    # Get all results for this session
    results = []
    for query_id in session.queries:
        query_results = DorkResult.query.filter_by(query_id=query_id).all()
        for res in query_results:
            results.append({
                'Query': DorkQuery.query.get(query_id).query,
                'URL': res.url,
                'Title': res.title,
                'Description': res.description,
                'Found At': res.found_at.isoformat(),
                'Vulnerable': res.is_vulnerable,
                'Vulnerability Type': res.vulnerability_type,
                'Domain': res.domain if hasattr(res, 'domain') else ''
            })
    
    if format_type == 'csv':
        # Create CSV
        df = pd.DataFrame(results)
        output = BytesIO()
        df.to_csv(output, index=False)
        output.seek(0)
        
        return send_file(
            output,
            mimetype='text/csv',
            as_attachment=True,
            download_name=f'session_{session_id}_results.csv'
        )
    
    elif format_type == 'json':
        return jsonify(results)
    
    else:
        return jsonify({'error': 'Unsupported format'}), 400

@api_bp.route('/analytics', methods=['GET'])
@jwt_required()
def get_analytics():
    """Get system analytics"""
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if not user.is_admin:
        return jsonify({'error': 'Unauthorized'}), 403
    
    # Total statistics
    total_queries = DorkQuery.query.count()
    total_results = DorkResult.query.count()
    total_sessions = SearchSession.query.count()
    total_users = User.query.count()
    
    # Category distribution
    categories = db.session.query(
        DorkQuery.category,
        db.func.count(DorkQuery.id).label('count')
    ).group_by(DorkQuery.category).all()
    
    # Recent activity
    recent_sessions = SearchSession.query.order_by(
        SearchSession.started_at.desc()
    ).limit(10).all()
    
    return jsonify({
        'total_queries': total_queries,
        'total_results': total_results,
        'total_sessions': total_sessions,
        'total_users': total_users,
        'categories': [{'name': c[0], 'count': c[1]} for c in categories],
        'recent_sessions': [{
            'id': s.id,
            'name': s.session_name,
            'started_at': s.started_at.isoformat(),
            'results_count': s.results_count,
            'user': s.user.username if s.user else 'Unknown'
        } for s in recent_sessions]
    })

@api_bp.route('/alerts', methods=['GET', 'POST'])
@jwt_required()
def manage_alerts():
    """Manage alerts"""
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if not user.is_admin:
        return jsonify({'error': 'Unauthorized'}), 403
    
    if request.method == 'POST':
        data = request.json
        
        alert = Alert(
            name=data['name'],
            query_pattern=data['query_pattern'],
            severity=data.get('severity', 'info'),
            notification_email=data.get('notification_email'),
            webhook_url=data.get('webhook_url'),
            is_active=data.get('is_active', True)
        )
        
        db.session.add(alert)
        db.session.commit()
        
        return jsonify({'success': True, 'alert_id': alert.id})
    
    else:
        # GET request
        alerts = Alert.query.order_by(Alert.id.desc()).all()
        
        return jsonify({
            'alerts': [{
                'id': a.id,
                'name': a.name,
                'query_pattern': a.query_pattern,
                'severity': a.severity,
                'triggered_count': a.triggered_count,
                'last_triggered': a.last_triggered.isoformat() if a.last_triggered else None,
                'is_active': a.is_active
            } for a in alerts]
        })

@api_bp.route('/dork-patterns', methods=['GET'])
@jwt_required()
def get_dork_patterns():
    """Get categorized dork patterns"""
    return jsonify(dork_engine.dork_patterns)
