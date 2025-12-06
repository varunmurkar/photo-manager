"""
Thumbnail generation service.

Generates multiple sizes of thumbnails for photos with caching,
regeneration on file changes, and WebP support for modern browsers.
"""

import os
from pathlib import Path
from typing import List, Tuple
import logging

from PIL import Image
from app.models import db, Photo, Job
from datetime import datetime

logger = logging.getLogger(__name__)


class ThumbnailGenerator:
    """Thumbnail generation service for photo previews."""
    
    def __init__(self, app):
        """
        Initialize thumbnail generator with app context.
        
        Args:
            app: Flask application instance
        """
        self.app = app
        self.config = app.config['PHOTO_MANAGER_CONFIG']
        self.thumbnail_dir = Path(self.config.get('thumbnails.cache_dir'))
        self.sizes = self.config.get('thumbnails.sizes', [250, 1080])
        self.quality = self.config.get('thumbnails.quality', 85)
        self.format = self.config.get('thumbnails.format', 'JPEG')
        self.webp_enabled = self.config.get('thumbnails.webp_enabled', True)
        self.webp_quality = self.config.get('thumbnails.webp_quality', 80)
        self.batch_size = self.config.get('thumbnails.batch_size', 100)
        
        # Ensure thumbnail directory exists
        self.thumbnail_dir.mkdir(parents=True, exist_ok=True)
    
    def generate_thumbnails(self, photo_id: int = None, force: bool = False) -> bool:
        """
        Generate thumbnails for a photo or all photos.
        
        Args:
            photo_id: Optional photo ID (if None, process all photos)
            force: Force regeneration even if thumbnails exist
            
        Returns:
            True if successful
        """
        with self.app.app_context():
            if photo_id:
                photo = Photo.query.get(photo_id)
                if photo:
                    return self._generate_photo_thumbnails(photo, force=force)
                return False
            else:
                # Generate for all photos without thumbnails
                photos = Photo.query.filter(
                    (Photo.thumbnail_path == None) | (Photo.thumbnail_path == '')
                ).all() if not force else Photo.query.all()
                
                total = len(photos)
                logger.info(f"Generating thumbnails for {total} photos")
                
                # Create job
                job = Job(
                    type='thumbnail',
                    status='running',
                    started_at=datetime.utcnow(),
                    total_items=total
                )
                db.session.add(job)
                db.session.commit()
                
                success_count = 0
                for i, photo in enumerate(photos):
                    if self._generate_photo_thumbnails(photo, force=force):
                        success_count += 1
                    
                    # Update job progress
                    if (i + 1) % self.batch_size == 0:
                        job.processed_items = i + 1
                        job.progress = int(((i + 1) / total) * 100)
                        db.session.commit()
                
                # Complete job
                job.status = 'completed'
                job.completed_at = datetime.utcnow()
                job.progress = 100
                job.processed_items = total
                job.message = f"Generated thumbnails for {success_count}/{total} photos"
                db.session.commit()
                
                logger.info(f"Thumbnail generation complete: {success_count}/{total}")
                
                return True
    
    def _generate_photo_thumbnails(self, photo: Photo, force: bool = False) -> bool:
        """
        Generate thumbnails for a single photo.
        
        Args:
            photo: Photo model instance
            force: Force regeneration even if thumbnail exists
            
        Returns:
            True if successful
        """
        try:
            filepath = Path(photo.filepath)
            
            # Check if file exists
            if not filepath.exists():
                logger.warning(f"Photo file not found: {filepath}")
                return False
            
            # Check if we need to regenerate
            if not force and photo.thumbnail_path:
                thumb_path = Path(photo.thumbnail_path)
                if thumb_path.exists():
                    # Check if source is newer than thumbnail
                    source_mtime = filepath.stat().st_mtime
                    thumb_mtime = thumb_path.stat().st_mtime
                    if source_mtime <= thumb_mtime:
                        return True  # Thumbnail is up to date
            
            # Create subdirectory based on file hash for better organization
            hash_prefix = photo.file_hash[:2]
            thumb_subdir = self.thumbnail_dir / hash_prefix
            thumb_subdir.mkdir(parents=True, exist_ok=True)
            
            # Generate thumbnails for each size
            with Image.open(filepath) as img:
                # Convert RGBA to RGB if needed (for JPEG)
                if img.mode in ('RGBA', 'LA', 'P'):
                    background = Image.new('RGB', img.size, (255, 255, 255))
                    if img.mode == 'P':
                        img = img.convert('RGBA')
                    background.paste(img, mask=img.split()[-1] if img.mode in ('RGBA', 'LA') else None)
                    img = background
                elif img.mode != 'RGB':
                    img = img.convert('RGB')
                
                # Generate primary thumbnail (largest size)
                primary_size = max(self.sizes)
                primary_thumb = self._resize_image(img, primary_size)
                
                # Save primary thumbnail
                thumb_filename = f"{photo.file_hash}_{primary_size}.jpg"
                thumb_path = thumb_subdir / thumb_filename
                primary_thumb.save(thumb_path, self.format, quality=self.quality, optimize=True)
                
                # Save WebP version if enabled
                if self.webp_enabled:
                    webp_filename = f"{photo.file_hash}_{primary_size}.webp"
                    webp_path = thumb_subdir / webp_filename
                    primary_thumb.save(webp_path, 'WebP', quality=self.webp_quality)
                
                # Generate smaller thumbnails
                for size in self.sizes:
                    if size != primary_size:
                        thumb = self._resize_image(img, size)
                        thumb_filename = f"{photo.file_hash}_{size}.jpg"
                        thumb_path_sized = thumb_subdir / thumb_filename
                        thumb.save(thumb_path_sized, self.format, quality=self.quality, optimize=True)
                        
                        if self.webp_enabled:
                            webp_filename = f"{photo.file_hash}_{size}.webp"
                            webp_path_sized = thumb_subdir / webp_filename
                            thumb.save(webp_path_sized, 'WebP', quality=self.webp_quality)
            
            # Update photo record with thumbnail path (primary/largest)
            photo.thumbnail_path = str(thumb_path)
            db.session.commit()
            
            return True
        
        except Exception as e:
            logger.error(f"Error generating thumbnail for {photo.filepath}: {e}")
            return False
    
    def _resize_image(self, img: Image.Image, max_size: int) -> Image.Image:
        """
        Resize image maintaining aspect ratio.
        
        Args:
            img: PIL Image object
            max_size: Maximum dimension (width or height)
            
        Returns:
            Resized PIL Image
        """
        # Calculate new size maintaining aspect ratio
        width, height = img.size
        
        if width > height:
            new_width = max_size
            new_height = int(height * (max_size / width))
        else:
            new_height = max_size
            new_width = int(width * (max_size / height))
        
        # Use high-quality Lanczos resampling
        return img.resize((new_width, new_height), Image.Resampling.LANCZOS)
    
    def get_thumbnail_path(self, photo: Photo, size: int = None, webp: bool = False) -> str:
        """
        Get path to thumbnail for a photo.
        
        Args:
            photo: Photo model instance
            size: Desired thumbnail size (default: largest)
            webp: Return WebP version if available
            
        Returns:
            Path to thumbnail file or None
        """
        if not photo.file_hash:
            return None
        
        if size is None:
            size = max(self.sizes)
        
        hash_prefix = photo.file_hash[:2]
        extension = 'webp' if webp and self.webp_enabled else 'jpg'
        thumb_filename = f"{photo.file_hash}_{size}.{extension}"
        thumb_path = self.thumbnail_dir / hash_prefix / thumb_filename
        
        if thumb_path.exists():
            return str(thumb_path)
        
        return None
    
    def cleanup_orphaned_thumbnails(self) -> int:
        """
        Remove thumbnails for photos no longer in database.
        
        Returns:
            Number of thumbnails removed
        """
        with self.app.app_context():
            # Get all photo hashes from database
            existing_hashes = {photo.file_hash for photo in Photo.query.all()}
            
            removed_count = 0
            
            # Scan thumbnail directory
            for hash_dir in self.thumbnail_dir.iterdir():
                if not hash_dir.is_dir():
                    continue
                
                for thumb_file in hash_dir.iterdir():
                    if thumb_file.is_file():
                        # Extract hash from filename
                        file_hash = thumb_file.stem.split('_')[0]
                        
                        if file_hash not in existing_hashes:
                            thumb_file.unlink()
                            removed_count += 1
                
                # Remove empty directories
                if not any(hash_dir.iterdir()):
                    hash_dir.rmdir()
            
            logger.info(f"Cleaned up {removed_count} orphaned thumbnails")
            
            return removed_count
