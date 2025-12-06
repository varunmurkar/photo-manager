"""
Tagging service for photos.

Provides functionality for creating, managing, and applying tags to photos.
"""

import logging
from typing import List, Dict, Any

from app.models import db, Photo, Tag, PhotoTag

logger = logging.getLogger(__name__)


class TagService:
    """Tag management service."""
    
    def __init__(self, app):
        """
        Initialize tag service with app context.
        
        Args:
            app: Flask application instance
        """
        self.app = app
    
    def create_tag(self, name: str, color: str = '#3B82F6') -> Tag:
        """
        Create a new tag.
        
        Args:
            name: Tag name
            color: Hex color code for UI
            
        Returns:
            Tag instance
        """
        with self.app.app_context():
            # Check if tag already exists
            existing_tag = Tag.query.filter_by(name=name).first()
            if existing_tag:
                return existing_tag
            
            tag = Tag(name=name, color=color)
            db.session.add(tag)
            db.session.commit()
            
            logger.info(f"Created tag: {name}")
            
            return tag
    
    def get_all_tags(self) -> List[Tag]:
        """
        Get all tags.
        
        Returns:
            List of Tag instances
        """
        with self.app.app_context():
            return Tag.query.order_by(Tag.name).all()
    
    def get_tag(self, tag_id: int) -> Tag:
        """
        Get tag by ID.
        
        Args:
            tag_id: Tag ID
            
        Returns:
            Tag instance or None
        """
        with self.app.app_context():
            return Tag.query.get(tag_id)
    
    def update_tag(self, tag_id: int, name: str = None, color: str = None) -> Tag:
        """
        Update tag.
        
        Args:
            tag_id: Tag ID
            name: New tag name (optional)
            color: New color (optional)
            
        Returns:
            Updated Tag instance
        """
        with self.app.app_context():
            tag = Tag.query.get(tag_id)
            if not tag:
                return None
            
            if name:
                tag.name = name
            if color:
                tag.color = color
            
            db.session.commit()
            
            logger.info(f"Updated tag: {tag.name}")
            
            return tag
    
    def delete_tag(self, tag_id: int) -> bool:
        """
        Delete tag.
        
        Args:
            tag_id: Tag ID
            
        Returns:
            True if successful
        """
        with self.app.app_context():
            tag = Tag.query.get(tag_id)
            if not tag:
                return False
            
            db.session.delete(tag)
            db.session.commit()
            
            logger.info(f"Deleted tag: {tag.name}")
            
            return True
    
    def add_tag_to_photo(self, photo_id: int, tag_name: str) -> bool:
        """
        Add tag to photo.
        
        Args:
            photo_id: Photo ID
            tag_name: Tag name
            
        Returns:
            True if successful
        """
        with self.app.app_context():
            photo = Photo.query.get(photo_id)
            if not photo:
                return False
            
            # Get or create tag
            tag = Tag.query.filter_by(name=tag_name).first()
            if not tag:
                tag = self.create_tag(tag_name)
            
            # Check if already tagged
            if tag in photo.tags:
                return True
            
            photo.tags.append(tag)
            db.session.commit()
            
            logger.info(f"Added tag '{tag_name}' to photo {photo.filename}")
            
            return True
    
    def remove_tag_from_photo(self, photo_id: int, tag_id: int) -> bool:
        """
        Remove tag from photo.
        
        Args:
            photo_id: Photo ID
            tag_id: Tag ID
            
        Returns:
            True if successful
        """
        with self.app.app_context():
            photo = Photo.query.get(photo_id)
            tag = Tag.query.get(tag_id)
            
            if not photo or not tag:
                return False
            
            if tag in photo.tags:
                photo.tags.remove(tag)
                db.session.commit()
                
                logger.info(f"Removed tag '{tag.name}' from photo {photo.filename}")
            
            return True
    
    def bulk_add_tags(self, photo_ids: List[int], tag_names: List[str]) -> int:
        """
        Add multiple tags to multiple photos.
        
        Args:
            photo_ids: List of photo IDs
            tag_names: List of tag names
            
        Returns:
            Number of tags added
        """
        with self.app.app_context():
            count = 0
            
            # Get or create all tags
            tags = []
            for tag_name in tag_names:
                tag = Tag.query.filter_by(name=tag_name).first()
                if not tag:
                    tag = self.create_tag(tag_name)
                tags.append(tag)
            
            # Add tags to photos
            for photo_id in photo_ids:
                photo = Photo.query.get(photo_id)
                if not photo:
                    continue
                
                for tag in tags:
                    if tag not in photo.tags:
                        photo.tags.append(tag)
                        count += 1
            
            db.session.commit()
            
            logger.info(f"Bulk added {count} tag associations")
            
            return count
    
    def get_photo_tags(self, photo_id: int) -> List[Tag]:
        """
        Get all tags for a photo.
        
        Args:
            photo_id: Photo ID
            
        Returns:
            List of Tag instances
        """
        with self.app.app_context():
            photo = Photo.query.get(photo_id)
            if not photo:
                return []
            
            return list(photo.tags)
