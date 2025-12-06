"""
Main routes for Photo Manager.

Provides web interface pages for browsing and viewing photos.
"""

from flask import Blueprint, render_template, current_app, send_file, abort, request
from app.models import Photo, Tag, LibraryStats, Job
from app.services.scanner import PhotoScanner
from app.services.thumbnail import ThumbnailGenerator
from app.services.metadata import MetadataExtractor
from pathlib import Path
import threading

main_bp = Blueprint('main', __name__)


@main_bp.route('/')
def index():
    """Gallery home page."""
    # Get view mode from query params
    view_mode = request.args.get('view', 'grid')  # grid, list, timeline
    
    # Get library stats
    stats = LibraryStats.query.first()
    total_photos = stats.total_photos if stats else Photo.query.count()
    
    # Get recent photos for initial display
    photos = Photo.query.order_by(Photo.date_taken.desc()).limit(50).all()
    
    # Get all tags for filter sidebar
    tags = Tag.query.order_by(Tag.name).all()
    
    return render_template('index.html',
                           view_mode=view_mode,
                           total_photos=total_photos,
                           photos=photos,
                           tags=tags)


@main_bp.route('/photo/<int:photo_id>')
def photo_viewer(photo_id):
    """Individual photo viewer page."""
    photo = Photo.query.get_or_404(photo_id)
    
    # Get previous and next photos
    prev_photo = Photo.query.filter(Photo.date_taken < photo.date_taken).order_by(Photo.date_taken.desc()).first()
    next_photo = Photo.query.filter(Photo.date_taken > photo.date_taken).order_by(Photo.date_taken.asc()).first()
    
    return render_template('viewer.html',
                           photo=photo,
                           prev_photo=prev_photo,
                           next_photo=next_photo)


@main_bp.route('/timeline')
def timeline():
    """Timeline view grouped by date."""
    group_by = request.args.get('group', 'month')  # day, month, year
    
    from app.services.search import SearchService
    search_service = SearchService(current_app)
    timeline_groups = search_service.get_timeline_groups(group_by=group_by)
    
    return render_template('timeline.html',
                           timeline_groups=timeline_groups,
                           group_by=group_by)


@main_bp.route('/stats')
def stats():
    """Library statistics dashboard."""
    stats = LibraryStats.query.first()
    
    # Get additional stats
    total_photos = Photo.query.count()
    total_tags = Tag.query.count()
    recent_jobs = Job.query.order_by(Job.created_at.desc()).limit(10).all()
    
    # Get format breakdown
    if stats:
        format_breakdown = stats.format_breakdown
    else:
        # Calculate on the fly
        from sqlalchemy import func
        format_breakdown = dict(
            Photo.query.with_entities(Photo.format, func.count(Photo.id))
            .group_by(Photo.format)
            .all()
        )
    
    return render_template('stats.html',
                           stats=stats,
                           total_photos=total_photos,
                           total_tags=total_tags,
                           recent_jobs=recent_jobs,
                           format_breakdown=format_breakdown)


@main_bp.route('/scan')
def scan_page():
    """Photo scanning page."""
    active_jobs = Job.query.filter(Job.status.in_(['pending', 'running'])).all()
    recent_jobs = Job.query.order_by(Job.created_at.desc()).limit(10).all()
    
    return render_template('scan.html',
                           active_jobs=active_jobs,
                           recent_jobs=recent_jobs)


@main_bp.route('/settings')
def settings():
    """Application settings page."""
    config = current_app.config['PHOTO_MANAGER_CONFIG']
    
    return render_template('settings.html',
                           photos_dir=str(config.photos_dir),
                           config=config)


@main_bp.route('/image/<int:photo_id>')
def serve_image(photo_id):
    """Serve original image file."""
    photo = Photo.query.get_or_404(photo_id)
    
    filepath = Path(photo.filepath)
    if not filepath.exists():
        abort(404)
    
    return send_file(filepath, mimetype=f'image/{photo.format.lower()}')


@main_bp.route('/thumbnail/<int:photo_id>')
def serve_thumbnail(photo_id):
    """Serve thumbnail image."""
    photo = Photo.query.get_or_404(photo_id)
    
    # Get size from query params
    size = request.args.get('size', 250, type=int)
    webp = request.args.get('webp', 'false').lower() == 'true'
    
    # Get thumbnail path
    thumb_gen = ThumbnailGenerator(current_app)
    thumb_path = thumb_gen.get_thumbnail_path(photo, size=size, webp=webp)
    
    if not thumb_path or not Path(thumb_path).exists():
        # Generate thumbnail on the fly
        thumb_gen.generate_thumbnails(photo_id=photo_id)
        thumb_path = thumb_gen.get_thumbnail_path(photo, size=size, webp=webp)
    
    if not thumb_path:
        abort(404)
    
    mimetype = 'image/webp' if webp else 'image/jpeg'
    return send_file(thumb_path, mimetype=mimetype)


def _run_scan_background(app):
    """Run photo scan in background thread."""
    scanner = PhotoScanner(app)
    scanner.scan()


@main_bp.route('/trigger-scan')
def trigger_scan():
    """Trigger background photo scan."""
    # Start scan in background thread
    thread = threading.Thread(target=_run_scan_background, args=(current_app._get_current_object(),))
    thread.daemon = True
    thread.start()
    
    return {'status': 'started', 'message': 'Photo scan started in background'}
