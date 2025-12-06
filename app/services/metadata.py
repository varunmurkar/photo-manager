"""
Metadata extraction service.

Extracts EXIF and other metadata from photos using Pillow.
"""

import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any

from PIL import Image
from PIL.ExifTags import TAGS, GPSTAGS

from app.models import db, Photo

logger = logging.getLogger(__name__)


class MetadataExtractor:
    """Metadata extraction service for photos."""
    
    def __init__(self, app):
        """
        Initialize metadata extractor with app context.
        
        Args:
            app: Flask application instance
        """
        self.app = app
    
    def extract_metadata(self, photo: Photo) -> Dict[str, Any]:
        """
        Extract comprehensive metadata from photo.
        
        Args:
            photo: Photo model instance
            
        Returns:
            Dictionary with extracted metadata
        """
        filepath = Path(photo.filepath)
        
        if not filepath.exists():
            logger.warning(f"Photo file not found: {filepath}")
            return {}
        
        metadata = {}
        
        try:
            # Extract EXIF using Pillow
            with Image.open(filepath) as img:
                exif_data = img.getexif()
                
                if exif_data:
                    for tag_id, value in exif_data.items():
                        tag_name = TAGS.get(tag_id, tag_id)
                        
                        # Convert to serializable format
                        if isinstance(value, bytes):
                            try:
                                value = value.decode('utf-8', errors='ignore')
                            except:
                                value = str(value)
                        
                        metadata[tag_name] = value
                    
                    # Extract GPS data if available
                    if 'GPSInfo' in metadata:
                        gps_data = self._extract_gps_data(metadata['GPSInfo'])
                        if gps_data:
                            metadata['GPS'] = gps_data
            
            # Try exifread for more comprehensive EXIF data
            exifread_data = self._extract_exifread_metadata(filepath)
            if exifread_data:
                metadata.update(exifread_data)
            
            # Extract date taken
            date_taken = self._extract_date_taken(metadata)
            if date_taken:
                photo.date_taken = date_taken
            
            # Extract camera info
            camera_info = self._extract_camera_info(metadata)
            if camera_info:
                metadata['Camera'] = camera_info
            
            # Store metadata in photo
            photo.set_metadata(metadata)
            db.session.commit()
            
            return metadata
        
        except Exception as e:
            logger.error(f"Error extracting metadata from {filepath}: {e}")
            return {}
    
    def _extract_exifread_metadata(self, filepath: Path) -> Dict[str, Any]:
        """
        Extract metadata using exifread library (deprecated - using Pillow only).
        
        Args:
            filepath: Path to photo file
            
        Returns:
            Empty dictionary (deprecated method)
        """
        return {}
    
    def _extract_gps_data(self, gps_info: Dict) -> Dict[str, Any]:
        """
        Extract GPS coordinates from GPS EXIF data.
        
        Args:
            gps_info: GPS EXIF data dictionary
            
        Returns:
            Dictionary with GPS coordinates
        """
        try:
            gps_data = {}
            
            for key, value in gps_info.items():
                tag_name = GPSTAGS.get(key, key)
                gps_data[tag_name] = value
            
            # Calculate decimal coordinates if available
            if 'GPSLatitude' in gps_data and 'GPSLongitude' in gps_data:
                lat = self._convert_to_degrees(gps_data['GPSLatitude'])
                lon = self._convert_to_degrees(gps_data['GPSLongitude'])
                
                # Apply latitude/longitude reference
                if gps_data.get('GPSLatitudeRef') == 'S':
                    lat = -lat
                if gps_data.get('GPSLongitudeRef') == 'W':
                    lon = -lon
                
                gps_data['DecimalLatitude'] = lat
                gps_data['DecimalLongitude'] = lon
            
            return gps_data
        
        except Exception as e:
            logger.error(f"Error extracting GPS data: {e}")
            return {}
    
    def _convert_to_degrees(self, value) -> float:
        """
        Convert GPS coordinates to decimal degrees.
        
        Args:
            value: GPS coordinate tuple (degrees, minutes, seconds)
            
        Returns:
            Decimal degrees
        """
        d, m, s = value
        return float(d) + float(m) / 60.0 + float(s) / 3600.0
    
    def _extract_date_taken(self, metadata: Dict) -> datetime:
        """
        Extract date taken from metadata.
        
        Args:
            metadata: Metadata dictionary
            
        Returns:
            datetime object or None
        """
        # Try different EXIF tags for date
        date_tags = [
            'DateTime',
            'DateTimeOriginal',
            'DateTimeDigitized',
            'EXIF DateTimeOriginal',
            'EXIF DateTimeDigitized'
        ]
        
        for tag in date_tags:
            if tag in metadata:
                date_str = str(metadata[tag])
                
                # Try to parse date
                try:
                    # EXIF date format: "YYYY:MM:DD HH:MM:SS"
                    return datetime.strptime(date_str, "%Y:%m:%d %H:%M:%S")
                except ValueError:
                    try:
                        # Alternative format
                        return datetime.strptime(date_str, "%Y-%m-%d %H:%M:%S")
                    except ValueError:
                        continue
        
        return None
    
    def _extract_camera_info(self, metadata: Dict) -> Dict[str, str]:
        """
        Extract camera information from metadata.
        
        Args:
            metadata: Metadata dictionary
            
        Returns:
            Dictionary with camera info
        """
        camera_info = {}
        
        # Camera make and model
        if 'Make' in metadata:
            camera_info['Make'] = str(metadata['Make'])
        if 'Model' in metadata:
            camera_info['Model'] = str(metadata['Model'])
        
        # Shooting settings
        if 'ISOSpeedRatings' in metadata or 'ISO' in metadata:
            camera_info['ISO'] = str(metadata.get('ISOSpeedRatings', metadata.get('ISO', '')))
        
        if 'FNumber' in metadata or 'EXIF FNumber' in metadata:
            f_number = metadata.get('FNumber', metadata.get('EXIF FNumber', ''))
            if f_number:
                camera_info['Aperture'] = f"f/{f_number}"
        
        if 'ExposureTime' in metadata or 'EXIF ExposureTime' in metadata:
            exposure = metadata.get('ExposureTime', metadata.get('EXIF ExposureTime', ''))
            if exposure:
                camera_info['ShutterSpeed'] = str(exposure)
        
        if 'FocalLength' in metadata or 'EXIF FocalLength' in metadata:
            focal_length = metadata.get('FocalLength', metadata.get('EXIF FocalLength', ''))
            if focal_length:
                camera_info['FocalLength'] = f"{focal_length}mm"
        
        if 'LensModel' in metadata:
            camera_info['Lens'] = str(metadata['LensModel'])
        
        return camera_info
    
    def batch_extract_metadata(self, photo_ids: list = None):
        """
        Extract metadata for multiple photos.
        
        Args:
            photo_ids: List of photo IDs (if None, process all photos)
        """
        with self.app.app_context():
            if photo_ids:
                photos = Photo.query.filter(Photo.id.in_(photo_ids)).all()
            else:
                # Only process photos without metadata
                photos = Photo.query.filter(
                    (Photo.metadata_json == None) | (Photo.metadata_json == '')
                ).all()
            
            total = len(photos)
            logger.info(f"Extracting metadata for {total} photos")
            
            for i, photo in enumerate(photos):
                self.extract_metadata(photo)
                
                if (i + 1) % 100 == 0:
                    logger.info(f"Processed {i + 1}/{total} photos")
            
            logger.info(f"Metadata extraction complete for {total} photos")
