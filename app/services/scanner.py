"""
Photo scanning service.

Recursively scans photo directories, computes file hashes,
and updates the database with new/modified/deleted photos.
"""

import os
import hashlib
from pathlib import Path
from datetime import datetime
from typing import List, Set, Tuple
import logging

from PIL import Image
from app.models import db, Photo, Job

logger = logging.getLogger(__name__)


class PhotoScanner:
    """Photo scanning service for indexing photo libraries."""
    
    def __init__(self, app):
        """
        Initialize scanner with app context.
        
        Args:
            app: Flask application instance
        """
        self.app = app
        self.config = app.config['PHOTO_MANAGER_CONFIG']
        self.photos_dir = self.config.photos_dir
        self.batch_size = self.config.get('scanning.batch_size', 100)
        self.supported_formats = set(self.config.get('scanning.formats', []))
        self.exclude_patterns = self.config.get('scanning.exclude', [])
        self.hash_algorithm = self.config.get('scanning.hash_algorithm', 'sha256')
    
    def scan(self, job_id: int = None) -> dict:
        """
        Scan photos directory and update database.
        
        Args:
            job_id: Optional job ID for progress tracking
            
        Returns:
            Dictionary with scan results
        """
        logger.info(f"Starting photo scan of {self.photos_dir}")
        
        with self.app.app_context():
            # Get or create job
            if job_id:
                job = Job.query.get(job_id)
                if job:
                    job.status = 'running'
                    job.started_at = datetime.utcnow()
                    db.session.commit()
            else:
                job = Job(type='scan', status='running', started_at=datetime.utcnow())
                db.session.add(job)
                db.session.commit()
                job_id = job.id
            
            # Find all image files
            image_files = self._find_image_files()
            total_files = len(image_files)
            
            job.total_items = total_files
            db.session.commit()
            
            logger.info(f"Found {total_files} image files")
            
            # Get existing photos from database
            existing_photos = {photo.filepath: photo for photo in Photo.query.all()}
            existing_paths = set(existing_photos.keys())
            current_paths = set(str(f) for f in image_files)
            
            # Determine what needs to be done
            new_paths = current_paths - existing_paths
            deleted_paths = existing_paths - current_paths
            potentially_modified = current_paths & existing_paths
            
            results = {
                'total_scanned': total_files,
                'new': 0,
                'modified': 0,
                'deleted': 0,
                'unchanged': 0
            }
            
            # Process new photos
            new_photos = []
            for i, filepath in enumerate(new_paths):
                try:
                    photo_data = self._extract_photo_data(Path(filepath))
                    if photo_data:
                        new_photos.append(photo_data)
                        
                        # Batch insert
                        if len(new_photos) >= self.batch_size:
                            self._batch_insert_photos(new_photos)
                            results['new'] += len(new_photos)
                            new_photos = []
                            
                            # Update job progress
                            job.processed_items = results['new'] + results['modified'] + results['deleted']
                            job.progress = int((job.processed_items / total_files) * 100)
                            db.session.commit()
                
                except Exception as e:
                    logger.error(f"Error processing {filepath}: {e}")
            
            # Insert remaining photos
            if new_photos:
                self._batch_insert_photos(new_photos)
                results['new'] += len(new_photos)
            
            # Check for modified photos
            for filepath in potentially_modified:
                try:
                    existing_photo = existing_photos[filepath]
                    current_hash = self._compute_file_hash(Path(filepath))
                    
                    if current_hash != existing_photo.file_hash:
                        # Photo was modified, update it
                        photo_data = self._extract_photo_data(Path(filepath))
                        if photo_data:
                            for key, value in photo_data.items():
                                setattr(existing_photo, key, value)
                            existing_photo.date_modified = datetime.utcnow()
                            results['modified'] += 1
                    else:
                        results['unchanged'] += 1
                    
                    # Update job progress periodically
                    if (results['modified'] + results['unchanged']) % self.batch_size == 0:
                        job.processed_items = results['new'] + results['modified'] + results['deleted']
                        job.progress = int((job.processed_items / total_files) * 100)
                        db.session.commit()
                
                except Exception as e:
                    logger.error(f"Error checking {filepath}: {e}")
                    results['unchanged'] += 1
            
            # Delete photos that no longer exist
            for filepath in deleted_paths:
                try:
                    photo = existing_photos[filepath]
                    db.session.delete(photo)
                    results['deleted'] += 1
                except Exception as e:
                    logger.error(f"Error deleting {filepath}: {e}")
            
            # Commit all changes
            db.session.commit()
            
            # Update job status
            job.status = 'completed'
            job.completed_at = datetime.utcnow()
            job.progress = 100
            job.processed_items = results['new'] + results['modified'] + results['deleted']
            job.message = f"Scanned {results['total_scanned']} files: {results['new']} new, {results['modified']} modified, {results['deleted']} deleted"
            db.session.commit()
            
            logger.info(f"Scan complete: {results}")
            
            return results
    
    def _find_image_files(self) -> List[Path]:
        """
        Find all image files in photos directory.
        
        Returns:
            List of Path objects for image files
        """
        image_files = []
        
        for root, dirs, files in os.walk(self.photos_dir, followlinks=self.config.get('scanning.follow_symlinks', False)):
            # Filter out excluded directories
            dirs[:] = [d for d in dirs if not self._is_excluded(os.path.join(root, d))]
            
            for file in files:
                filepath = Path(root) / file
                
                # Check if file has supported extension
                if filepath.suffix.lower() in self.supported_formats:
                    if not self._is_excluded(str(filepath)):
                        image_files.append(filepath)
        
        return image_files
    
    def _is_excluded(self, path: str) -> bool:
        """Check if path matches any exclude pattern."""
        from fnmatch import fnmatch
        path_obj = Path(path)
        
        for pattern in self.exclude_patterns:
            # Check against filename
            if fnmatch(path_obj.name, pattern):
                return True
            # Check against full path
            if fnmatch(str(path_obj), pattern):
                return True
        
        return False
    
    def _compute_file_hash(self, filepath: Path) -> str:
        """
        Compute SHA256 hash of file.
        
        Args:
            filepath: Path to file
            
        Returns:
            Hex digest of file hash
        """
        hash_obj = hashlib.sha256()
        
        with open(filepath, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b''):
                hash_obj.update(chunk)
        
        return hash_obj.hexdigest()
    
    def _extract_photo_data(self, filepath: Path) -> dict:
        """
        Extract photo data including dimensions and basic metadata.
        
        Args:
            filepath: Path to photo file
            
        Returns:
            Dictionary with photo data
        """
        try:
            file_hash = self._compute_file_hash(filepath)
            file_size = filepath.stat().st_size
            
            # Open image to get dimensions and format
            with Image.open(filepath) as img:
                width, height = img.size
                format_name = img.format
            
            # Try to get date taken from file modification time (will be replaced by EXIF later)
            date_taken = datetime.fromtimestamp(filepath.stat().st_mtime)
            
            return {
                'filename': filepath.name,
                'filepath': str(filepath),
                'file_hash': file_hash,
                'file_size': file_size,
                'width': width,
                'height': height,
                'format': format_name,
                'date_taken': date_taken,
                'date_added': datetime.utcnow(),
                'date_modified': datetime.utcnow()
            }
        
        except Exception as e:
            logger.error(f"Error extracting data from {filepath}: {e}")
            return None
    
    def _batch_insert_photos(self, photo_data_list: List[dict]):
        """
        Batch insert photos into database.
        
        Args:
            photo_data_list: List of photo data dictionaries
        """
        try:
            for photo_data in photo_data_list:
                photo = Photo(**photo_data)
                db.session.add(photo)
            db.session.commit()
        except Exception as e:
            logger.error(f"Error batch inserting photos: {e}")
            db.session.rollback()
