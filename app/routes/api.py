"""
API routes for Photo Manager.

Provides RESTful API endpoints for AJAX and future integrations.
"""

from flask import Blueprint, request, jsonify, current_app
from app.models import db, Photo, Tag, Job, LibraryStats
from app.services.scanner import PhotoScanner
from app.services.thumbnail import ThumbnailGenerator
from app.services.metadata import MetadataExtractor
from app.services.search import SearchService
from app.services.tags import TagService
from datetime import datetime
import threading

api_bp = Blueprint('api', __name__)


@api_bp.route('/photos', methods=['GET'])
def get_photos():
    """Get paginated list of photos with optional filters."""
    # Get query parameters
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 50, type=int)
    query = request.args.get('q', '')
    tags = request.args.getlist('tags')
    format_filter = request.args.get('format')
    sort_by = request.args.get('sort_by', 'date_taken')
    sort_order = request.args.get('sort_order', 'desc')
    
    # Date filters
    date_from = request.args.get('date_from')
    date_to = request.args.get('date_to')
    
    if date_from:
        date_from = datetime.fromisoformat(date_from)
    if date_to:
        date_to = datetime.fromisoformat(date_to)
    
    # Use search service
    search_service = SearchService(current_app)
    results = search_service.search(
        query=query,
        tags=tags,
        date_from=date_from,
        date_to=date_to,
        format_filter=format_filter,
        page=page,
        per_page=per_page,
        sort_by=sort_by,
        sort_order=sort_order
    )
    
    return jsonify(results)


@api_bp.route('/photos/<int:photo_id>', methods=['GET'])
def get_photo(photo_id):
    """Get single photo details."""
    photo = Photo.query.get_or_404(photo_id)
    return jsonify(photo.to_dict())


@api_bp.route('/search', methods=['GET'])
def search_photos():
    """Search photos (alias for /photos with filters)."""
    return get_photos()


@api_bp.route('/timeline', methods=['GET'])
def get_timeline():
    """Get photos grouped by date for timeline view."""
    group_by = request.args.get('group_by', 'month')
    
    search_service = SearchService(current_app)
    timeline_groups = search_service.get_timeline_groups(group_by=group_by)
    
    return jsonify({'timeline': timeline_groups})


@api_bp.route('/tags', methods=['GET'])
def get_tags():
    """Get all tags."""
    tags = Tag.query.order_by(Tag.name).all()
    return jsonify({'tags': [tag.to_dict() for tag in tags]})


@api_bp.route('/tags', methods=['POST'])
def create_tag():
    """Create a new tag."""
    data = request.get_json()
    
    if not data or 'name' not in data:
        return jsonify({'error': 'Tag name is required'}), 400
    
    tag_service = TagService(current_app)
    tag = tag_service.create_tag(
        name=data['name'],
        color=data.get('color', '#3B82F6')
    )
    
    return jsonify(tag.to_dict()), 201


@api_bp.route('/tags/<int:tag_id>', methods=['PUT'])
def update_tag(tag_id):
    """Update a tag."""
    data = request.get_json()
    
    tag_service = TagService(current_app)
    tag = tag_service.update_tag(
        tag_id=tag_id,
        name=data.get('name'),
        color=data.get('color')
    )
    
    if not tag:
        return jsonify({'error': 'Tag not found'}), 404
    
    return jsonify(tag.to_dict())


@api_bp.route('/tags/<int:tag_id>', methods=['DELETE'])
def delete_tag(tag_id):
    """Delete a tag."""
    tag_service = TagService(current_app)
    success = tag_service.delete_tag(tag_id)
    
    if not success:
        return jsonify({'error': 'Tag not found'}), 404
    
    return jsonify({'success': True})


@api_bp.route('/photos/<int:photo_id>/tags', methods=['PUT'])
def update_photo_tags(photo_id):
    """Update tags for a photo."""
    data = request.get_json()
    
    if not data or 'tags' not in data:
        return jsonify({'error': 'Tags list is required'}), 400
    
    photo = Photo.query.get_or_404(photo_id)
    tag_service = TagService(current_app)
    
    # Remove all existing tags
    photo.tags = []
    
    # Add new tags
    for tag_name in data['tags']:
        tag_service.add_tag_to_photo(photo_id, tag_name)
    
    return jsonify(photo.to_dict())


@api_bp.route('/photos/<int:photo_id>/tags', methods=['POST'])
def add_photo_tag(photo_id):
    """Add a tag to a photo."""
    data = request.get_json()
    
    if not data or 'tag' not in data:
        return jsonify({'error': 'Tag name is required'}), 400
    
    tag_service = TagService(current_app)
    success = tag_service.add_tag_to_photo(photo_id, data['tag'])
    
    if not success:
        return jsonify({'error': 'Photo not found'}), 404
    
    photo = Photo.query.get(photo_id)
    return jsonify(photo.to_dict())


@api_bp.route('/photos/<int:photo_id>/tags/<int:tag_id>', methods=['DELETE'])
def remove_photo_tag(photo_id, tag_id):
    """Remove a tag from a photo."""
    tag_service = TagService(current_app)
    success = tag_service.remove_tag_from_photo(photo_id, tag_id)
    
    if not success:
        return jsonify({'error': 'Photo or tag not found'}), 404
    
    photo = Photo.query.get(photo_id)
    return jsonify(photo.to_dict())


@api_bp.route('/photos/bulk-tag', methods=['POST'])
def bulk_tag_photos():
    """Add tags to multiple photos."""
    data = request.get_json()
    
    if not data or 'photo_ids' not in data or 'tags' not in data:
        return jsonify({'error': 'photo_ids and tags are required'}), 400
    
    tag_service = TagService(current_app)
    count = tag_service.bulk_add_tags(data['photo_ids'], data['tags'])
    
    return jsonify({'success': True, 'tags_added': count})


@api_bp.route('/metadata/<int:photo_id>', methods=['GET'])
def get_metadata(photo_id):
    """Get photo metadata."""
    photo = Photo.query.get_or_404(photo_id)
    
    # Extract metadata if not already done
    if not photo.metadata_json:
        metadata_extractor = MetadataExtractor(current_app)
        metadata_extractor.extract_metadata(photo)
    
    return jsonify({
        'photo_id': photo_id,
        'metadata': photo.get_metadata()
    })


@api_bp.route('/stats', methods=['GET'])
def get_stats():
    """Get library statistics."""
    stats = LibraryStats.query.first()
    
    if stats:
        return jsonify(stats.to_dict())
    
    # Calculate stats on the fly
    from sqlalchemy import func
    
    total_photos = Photo.query.count()
    total_size = db.session.query(func.sum(Photo.file_size)).scalar() or 0
    
    format_breakdown = dict(
        Photo.query.with_entities(Photo.format, func.count(Photo.id))
        .group_by(Photo.format)
        .all()
    )
    
    return jsonify({
        'total_photos': total_photos,
        'total_size': total_size,
        'format_breakdown': format_breakdown,
        'last_updated': datetime.utcnow().isoformat()
    })


def _run_scan_background(app):
    """Run photo scan in background thread."""
    scanner = PhotoScanner(app)
    scanner.scan()


@api_bp.route('/scan', methods=['POST'])
def trigger_scan():
    """Trigger background photo scan."""
    # Start scan in background thread
    thread = threading.Thread(target=_run_scan_background, args=(current_app._get_current_object(),))
    thread.daemon = True
    thread.start()
    
    return jsonify({'status': 'started', 'message': 'Photo scan started in background'})


@api_bp.route('/jobs/<int:job_id>', methods=['GET'])
def get_job(job_id):
    """Get job status and progress."""
    job = Job.query.get_or_404(job_id)
    return jsonify(job.to_dict())


@api_bp.route('/jobs', methods=['GET'])
def get_jobs():
    """Get all jobs with optional status filter."""
    status = request.args.get('status')
    
    query = Job.query.order_by(Job.created_at.desc())
    
    if status:
        query = query.filter_by(status=status)
    
    jobs = query.limit(50).all()
    
    return jsonify({'jobs': [job.to_dict() for job in jobs]})


@api_bp.route('/thumbnails/regenerate', methods=['POST'])
def regenerate_thumbnails():
    """Trigger thumbnail regeneration."""
    data = request.get_json() or {}
    photo_id = data.get('photo_id')
    
    thumb_gen = ThumbnailGenerator(current_app)
    
    if photo_id:
        # Regenerate for specific photo
        success = thumb_gen.generate_thumbnails(photo_id=photo_id, force=True)
        return jsonify({'success': success})
    else:
        # Regenerate all thumbnails in background
        def regenerate_all():
            thumb_gen.generate_thumbnails(force=True)
        
        thread = threading.Thread(target=regenerate_all)
        thread.daemon = True
        thread.start()
        
        return jsonify({'status': 'started', 'message': 'Thumbnail regeneration started'})


@api_bp.route('/thumbnails/cleanup', methods=['POST'])
def cleanup_thumbnails():
    """Clean up orphaned thumbnails."""
    thumb_gen = ThumbnailGenerator(current_app)
    removed_count = thumb_gen.cleanup_orphaned_thumbnails()
    
    return jsonify({'success': True, 'removed': removed_count})
