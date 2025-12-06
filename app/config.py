"""
Configuration management for Photo Manager.

Supports multiple configuration sources with precedence:
1. Command-line arguments (highest priority)
2. Environment variables
3. Configuration file (with include support)
4. Default values (lowest priority)
"""

import os
import yaml
from pathlib import Path
from typing import Any, Dict, List, Optional
from dotenv import load_dotenv


class Config:
    """Application configuration with modular file support."""
    
    def __init__(self, config_file: Optional[str] = None, cli_args: Optional[Dict[str, Any]] = None):
        """
        Initialize configuration.
        
        Args:
            config_file: Path to main configuration file
            cli_args: Command-line arguments dictionary
        """
        self.config_file = config_file or 'config.yaml'
        self.cli_args = cli_args or {}
        self._config = {}
        
        # Load in order of precedence (lowest to highest)
        self._load_defaults()
        self._load_config_file()
        self._load_env_vars()
        self._apply_cli_args()
    
    def _load_defaults(self):
        """Load default configuration values."""
        self._config = {
            'photos_dir': str(Path.home() / 'Photos'),
            'database': {
                'url': 'sqlite:///photo_library.db'
            },
            'thumbnails': {
                'sizes': [250, 1080],
                'quality': 85,
                'cache_dir': 'app/static/thumbnails',
                'format': 'JPEG',
                'webp_enabled': True,
                'webp_quality': 80,
                'batch_size': 100,
                'cleanup': {
                    'remove_orphaned': True,
                    'orphan_retention_days': 7
                }
            },
            'scanning': {
                'formats': ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff', '.tif', '.webp', '.heic', '.heif'],
                'batch_size': 100,
                'hash_algorithm': 'sha256',
                'recursive': True,
                'follow_symlinks': False,
                'exclude': ['.*', '**/thumbs.db', '**/.DS_Store'],
                'auto_scan_on_startup': False,
                'background_scan_interval_minutes': 0
            },
            'server': {
                'host': '127.0.0.1',
                'port': 5000,
                'debug': True,
                'threaded': True,
                'secret_key': None,
                'session': {
                    'permanent_session_lifetime': 86400,
                    'session_cookie_secure': False,
                    'session_cookie_httponly': True,
                    'session_cookie_samesite': 'Lax'
                }
            },
            'auth': {
                'enabled': False,
                'default_admin_user': 'admin',
                'default_admin_password': None
            },
            'logging': {
                'level': 'INFO',
                'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
                'file': 'photo_manager.log'
            }
        }
    
    def _load_config_file(self):
        """Load configuration from YAML file with include support."""
        if not os.path.exists(self.config_file):
            return
        
        with open(self.config_file, 'r') as f:
            file_config = yaml.safe_load(f) or {}
        
        # Handle includes (Hyprland-style)
        if 'include' in file_config:
            includes = file_config.pop('include')
            if isinstance(includes, str):
                includes = [includes]
            
            for include_path in includes:
                # Resolve relative to main config file directory
                config_dir = Path(self.config_file).parent
                include_file = config_dir / include_path
                
                if include_file.exists():
                    with open(include_file, 'r') as f:
                        include_config = yaml.safe_load(f) or {}
                        self._deep_merge(self._config, include_config)
        
        # Merge main config file
        self._deep_merge(self._config, file_config)
    
    def _load_env_vars(self):
        """Load configuration from environment variables."""
        load_dotenv()
        
        # Map environment variables to config keys
        env_mappings = {
            'PHOTOS_DIR': 'photos_dir',
            'DATABASE_URL': 'database.url',
            'SECRET_KEY': 'server.secret_key',
            'HOST': 'server.host',
            'PORT': 'server.port',
            'AUTH_ENABLED': 'auth.enabled',
            'FLASK_ENV': None,  # Special handling
            'LOG_LEVEL': 'logging.level'
        }
        
        for env_var, config_path in env_mappings.items():
            value = os.getenv(env_var)
            if value is not None and config_path:
                self._set_nested(config_path, value)
        
        # Special handling for FLASK_ENV
        if os.getenv('FLASK_ENV') == 'production':
            self._config['server']['debug'] = False
    
    def _apply_cli_args(self):
        """Apply command-line arguments (highest priority)."""
        for key, value in self.cli_args.items():
            if value is not None:
                self._set_nested(key, value)
    
    def _deep_merge(self, base: Dict, update: Dict):
        """Deep merge update dict into base dict."""
        for key, value in update.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                self._deep_merge(base[key], value)
            else:
                base[key] = value
    
    def _set_nested(self, path: str, value: Any):
        """Set a nested configuration value using dot notation."""
        keys = path.split('.')
        config = self._config
        
        for key in keys[:-1]:
            if key not in config:
                config[key] = {}
            config = config[key]
        
        # Type conversion for known types
        final_key = keys[-1]
        if final_key == 'port':
            value = int(value)
        elif final_key in ['enabled', 'debug', 'threaded']:
            value = value.lower() in ('true', '1', 'yes') if isinstance(value, str) else bool(value)
        
        config[final_key] = value
    
    def get(self, path: str, default: Any = None) -> Any:
        """
        Get configuration value using dot notation.
        
        Args:
            path: Dot-separated path to config value (e.g., 'server.host')
            default: Default value if path not found
            
        Returns:
            Configuration value or default
        """
        keys = path.split('.')
        value = self._config
        
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return default
        
        return value
    
    def __getitem__(self, key: str) -> Any:
        """Allow dict-style access."""
        return self._config[key]
    
    def __contains__(self, key: str) -> bool:
        """Allow 'in' operator."""
        return key in self._config
    
    @property
    def photos_dir(self) -> Path:
        """Get photos directory as Path object."""
        path_str = self.get('photos_dir')
        return Path(path_str).expanduser().resolve()
    
    @property
    def database_url(self) -> str:
        """Get database URL."""
        return self.get('database.url')
    
    @property
    def secret_key(self) -> str:
        """Get or generate secret key."""
        key = self.get('server.secret_key')
        if not key:
            import secrets
            key = secrets.token_hex(32)
        return key
