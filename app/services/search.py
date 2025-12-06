"""
Search service for photos.

Provides search functionality by filename, date, tags, and other criteria.
"""

import logging
from datetime import datetime
from typing import List, Dict, Any
from sqlalchemy import or_, and_

from app.models import db, Photo, Tag

logger = logging.getLogger(__name__)


class SearchService:
    """Search service for photo library."""
    
    def __init__(self, app):
        """
        Initialize search service with app context.
        
        Args:
            app: Flask application instance
        """
        self.app = app
    
    def search(self, 
               query: str = None,
               tags: List[str] = None,
               date_from: datetime = None,
               date_to: datetime = None,
               format_filter: str = None,
               page: int = 1,
               per_page: int = 50,
               sort_by: str = 'date_taken',
               sort_order: str = 'desc') -> Dict[str, Any]:
        """
        Search photos with various filters.
        
        Args:
            query: Search query for filename
            tags: List of tag names to filter by
            date_from: Start date for filtering
            date_to: End date for filtering
            format_filter: Image format filter (JPEG, PNG, etc.)
            page: Page number (1-indexed)
            per_page: Results per page
            sort_by: Field to sort by (date_taken, date_added, filename)
            sort_order: Sort order (asc or desc)
            
        Returns:
            Dictionary with search results and pagination info
        """
        with self.app.app_context():
            # Build base query
            query_obj = Photo.query
            
            # Apply filters
            filters = []
            
            # Filename search
            if query:
                filters.append(Photo.filename.ilike(f'%{query}%'))
            
            # Date range filter
            if date_from:
                filters.append(Photo.date_taken >= date_from)
            if date_to:
                filters.append(Photo.date_taken <= date_to)
            
            # Format filter
            if format_filter:
                filters.append(Photo.format == format_filter.upper())
            
            # Apply all filters
            if filters:
                query_obj = query_obj.filter(and_(*filters))
            
            # Tag filter (if tags specified)
            if tags:
                tag_objects = Tag.query.filter(Tag.name.in_(tags)).all()
                tag_ids = [tag.id for tag in tag_objects]
                
                if tag_ids:
                    # Filter photos that have ALL specified tags
                    for tag_id in tag_ids:
                        query_obj = query_obj.filter(Photo.tags.any(Tag.id == tag_id))
            
            # Apply sorting
            sort_field = getattr(Photo, sort_by, Photo.date_taken)
            if sort_order == 'desc':
                query_obj = query_obj.order_by(sort_field.desc())
            else:
                query_obj = query_obj.order_by(sort_field.asc())
            
            # Apply pagination
            paginated = query_obj.paginate(page=page, per_page=per_page, error_out=False)
            
            return {
                'photos': [photo.to_dict() for photo in paginated.items],
                'total': paginated.total,
                'page': page,
                'per_page': per_page,
                'pages': paginated.pages,
                'has_next': paginated.has_next,
                'has_prev': paginated.has_prev
            }
    
    def get_timeline_groups(self, group_by: str = 'month') -> List[Dict[str, Any]]:
        """
        Get photos grouped by date for timeline view.
        
        Args:
            group_by: Grouping period (day, month, year)
            
        Returns:
            List of timeline groups with photo counts
        """
        with self.app.app_context():
            # This is a simplified version
            # In production, use database-specific grouping functions
            
            photos = Photo.query.order_by(Photo.date_taken.desc()).all()
            
            groups = {}
            for photo in photos:
                if not photo.date_taken:
                    continue
                
                # Determine group key based on grouping period
                if group_by == 'year':
                    key = photo.date_taken.strftime('%Y')
                    label = photo.date_taken.strftime('%Y')
                elif group_by == 'month':
                    key = photo.date_taken.strftime('%Y-%m')
                    label = photo.date_taken.strftime('%B %Y')
                else:  # day
                    key = photo.date_taken.strftime('%Y-%m-%d')
                    label = photo.date_taken.strftime('%B %d, %Y')
                
                if key not in groups:
                    groups[key] = {
                        'key': key,
                        'label': label,
                        'date': photo.date_taken,
                        'photos': []
                    }
                
                groups[key]['photos'].append(photo.to_dict())
            
            # Convert to list and sort
            timeline = list(groups.values())
            timeline.sort(key=lambda x: x['date'], reverse=True)
            
            return timeline
