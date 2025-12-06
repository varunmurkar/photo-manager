#!/usr/bin/env python
"""
Photo Manager - Application entry point.

Run with: python run.py
"""

import argparse
import sys
from pathlib import Path

from app import create_app


def parse_args():
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description='Photo Manager - Private Photo Library Viewer')
    
    parser.add_argument(
        '--config',
        type=str,
        default='config.yaml',
        help='Path to configuration file (default: config.yaml)'
    )
    
    parser.add_argument(
        '--photos-dir',
        type=str,
        help='Photos directory path (overrides config file)'
    )
    
    parser.add_argument(
        '--host',
        type=str,
        help='Server host (default: 127.0.0.1)'
    )
    
    parser.add_argument(
        '--port',
        type=int,
        help='Server port (default: 5000)'
    )
    
    parser.add_argument(
        '--debug',
        action='store_true',
        help='Enable debug mode'
    )
    
    parser.add_argument(
        '--scan',
        action='store_true',
        help='Run photo scan on startup'
    )
    
    parser.add_argument(
        '--generate-thumbnails',
        action='store_true',
        help='Generate thumbnails on startup'
    )
    
    return parser.parse_args()


def main():
    """Main application entry point."""
    args = parse_args()
    
    # Build CLI args dict for config
    cli_args = {}
    if args.photos_dir:
        cli_args['photos_dir'] = args.photos_dir
    if args.host:
        cli_args['server.host'] = args.host
    if args.port:
        cli_args['server.port'] = args.port
    if args.debug:
        cli_args['server.debug'] = True
    
    # Create Flask app
    app = create_app(config_file=args.config, cli_args=cli_args)
    config = app.config['PHOTO_MANAGER_CONFIG']
    
    # Startup tasks
    with app.app_context():
        # Check if photos directory exists
        if not config.photos_dir.exists():
            print(f"ERROR: Photos directory does not exist: {config.photos_dir}")
            print("Please create the directory or update the configuration.")
            sys.exit(1)
        
        # Run initial scan if requested or configured
        if args.scan or config.get('scanning.auto_scan_on_startup'):
            print(f"Scanning photos directory: {config.photos_dir}")
            from app.services.scanner import PhotoScanner
            scanner = PhotoScanner(app)
            results = scanner.scan()
            print(f"Scan complete: {results}")
        
        # Generate thumbnails if requested
        if args.generate_thumbnails:
            print("Generating thumbnails...")
            from app.services.thumbnail import ThumbnailGenerator
            thumb_gen = ThumbnailGenerator(app)
            thumb_gen.generate_thumbnails()
            print("Thumbnail generation complete")
    
    # Print startup info
    print("\n" + "="*60)
    print("Photo Manager - Private Photo Library Viewer")
    print("="*60)
    print(f"Photos Directory: {config.photos_dir}")
    print(f"Server: http://{config.get('server.host')}:{config.get('server.port')}")
    print(f"Debug Mode: {config.get('server.debug')}")
    print(f"Authentication: {'Enabled' if config.get('auth.enabled') else 'Disabled'}")
    print("="*60 + "\n")
    
    # Run Flask development server
    app.run(
        host=config.get('server.host'),
        port=config.get('server.port'),
        debug=config.get('server.debug'),
        threaded=config.get('server.threaded', True)
    )


if __name__ == '__main__':
    main()
