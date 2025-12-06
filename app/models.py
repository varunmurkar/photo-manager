"""
Database models for Photo Manager.
"""

from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
import json

db = SQLAlchemy()


class Photo(db.Model):
    """Photo model for storing photo metadata."""
    
    __tablename__ = 'photos'
    
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(255), nullable=False)
    filepath = db.Column(db.String(512), nullable=False, unique=True, index=True)
    file_hash = db.Column(db.String(64), nullable=False, index=True)  # SHA256
    file_size = db.Column(db.Integer)  # bytes
    width = db.Column(db.Integer)
    height = db.Column(db.Integer)
    format = db.Column(db.String(20))  # JPEG, PNG, etc.
    date_taken = db.Column(db.DateTime, index=True)  # From EXIF
    date_added = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    date_modified = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    thumbnail_path = db.Column(db.String(512))
    metadata_json = db.Column(db.Text)  # JSON-encoded EXIF metadata
    
    # Relationships
    tags = db.relationship('Tag', secondary='photo_tags', back_populates='photos', lazy='dynamic')
    
    def __repr__(self):
        return f'<Photo {self.filename}>'
    
    def get_metadata(self):
        """Get metadata as dictionary."""
        if self.metadata_json:
            return json.loads(self.metadata_json)
        return {}
    
    def set_metadata(self, value):
        """Set metadata from dictionary."""
        self.metadata_json = json.dumps(value) if value else None
    
    def to_dict(self):
        """Convert to dictionary for API responses."""
        return {
            'id': self.id,
            'filename': self.filename,
            'filepath': self.filepath,
            'file_hash': self.file_hash,
            'file_size': self.file_size,
            'width': self.width,
            'height': self.height,
            'format': self.format,
            'date_taken': self.date_taken.isoformat() if self.date_taken else None,
            'date_added': self.date_added.isoformat() if self.date_added else None,
            'date_modified': self.date_modified.isoformat() if self.date_modified else None,
            'thumbnail_path': self.thumbnail_path,
            'metadata': self.get_metadata(),
            'tags': [tag.to_dict() for tag in self.tags]
        }


class Tag(db.Model):
    """Tag model for categorizing photos."""
    
    __tablename__ = 'tags'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False, unique=True, index=True)
    color = db.Column(db.String(7), default='#3B82F6')  # Hex color for UI
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    photos = db.relationship('Photo', secondary='photo_tags', back_populates='tags', lazy='dynamic')
    
    def __repr__(self):
        return f'<Tag {self.name}>'
    
    def to_dict(self):
        """Convert to dictionary for API responses."""
        return {
            'id': self.id,
            'name': self.name,
            'color': self.color,
            'photo_count': self.photos.count()
        }


class PhotoTag(db.Model):
    """Association table for many-to-many relationship between photos and tags."""
    
    __tablename__ = 'photo_tags'
    
    photo_id = db.Column(db.Integer, db.ForeignKey('photos.id'), primary_key=True)
    tag_id = db.Column(db.Integer, db.ForeignKey('tags.id'), primary_key=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class User(UserMixin, db.Model):
    """User model for authentication (optional)."""
    
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    
    def set_password(self, password):
        """Hash and set password."""
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        """Check password against hash."""
        return check_password_hash(self.password_hash, password)
    
    def __repr__(self):
        return f'<User {self.username}>'


class Job(db.Model):
    """Job model for tracking background tasks."""
    
    __tablename__ = 'jobs'
    
    id = db.Column(db.Integer, primary_key=True)
    type = db.Column(db.String(50), nullable=False)  # scan, thumbnail, cleanup
    status = db.Column(db.String(20), default='pending')  # pending, running, completed, failed
    progress = db.Column(db.Integer, default=0)  # 0-100
    total_items = db.Column(db.Integer, default=0)
    processed_items = db.Column(db.Integer, default=0)
    message = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    started_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    
    def __repr__(self):
        return f'<Job {self.type} {self.status}>'
    
    def to_dict(self):
        """Convert to dictionary for API responses."""
        return {
            'id': self.id,
            'type': self.type,
            'status': self.status,
            'progress': self.progress,
            'total_items': self.total_items,
            'processed_items': self.processed_items,
            'message': self.message,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'started_at': self.started_at.isoformat() if self.started_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None
        }


class LibraryStats(db.Model):
    """Cached library statistics for dashboard."""
    
    __tablename__ = 'library_stats'
    
    id = db.Column(db.Integer, primary_key=True)
    total_photos = db.Column(db.Integer, default=0)
    total_size = db.Column(db.BigInteger, default=0)  # bytes
    formats = db.Column(db.Text)  # JSON-encoded format breakdown
    last_updated = db.Column(db.DateTime, default=datetime.utcnow)
    
    @property
    def format_breakdown(self):
        """Get format breakdown as dictionary."""
        if self.formats:
            return json.loads(self.formats)
        return {}
    
    @format_breakdown.setter
    def format_breakdown(self, value):
        """Set format breakdown from dictionary."""
        self.formats = json.dumps(value) if value else None
    
    def to_dict(self):
        """Convert to dictionary for API responses."""
        return {
            'total_photos': self.total_photos,
            'total_size': self.total_size,
            'format_breakdown': self.format_breakdown,
            'last_updated': self.last_updated.isoformat() if self.last_updated else None
        }
