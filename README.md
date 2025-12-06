# Photo Manager - Private Photo Library Viewer

A beautiful, fast, and private photo library viewer built with Flask and Python. Designed to run locally on your laptop with a modern web interface for browsing, organizing, and managing your photo collection.

![Photo Manager](https://img.shields.io/badge/python-3.8+-blue.svg)
![Flask](https://img.shields.io/badge/flask-3.0+-green.svg)
![License](https://img.shields.io/badge/license-MIT-blue.svg)

## ✨ Features

- **📸 Fast Photo Scanning**: Recursive directory scanning with batch processing (100 photos at a time)
- **🖼️ Smart Thumbnails**: Multiple sizes with WebP support for modern browsers
- **📊 EXIF Metadata**: Automatic extraction of camera info, GPS, and shooting settings
- **🏷️ Tagging System**: Organize photos with custom tags and colors
- **🔍 Powerful Search**: Filter by filename, date, tags, and format
- **📅 Timeline View**: Browse photos grouped by day, month, or year
- **🎨 Modern UI**: Beautiful dark theme with glassmorphism effects and smooth animations
- **📱 Responsive Design**: Optimized for desktop, tablet, and mobile devices
- **⚡ Performance**: Lazy loading, caching, and optimized queries
- **🔒 Privacy-First**: Runs entirely on your local machine (optional auth for network access)

## 🚀 Quick Start

### Prerequisites

- Python 3.8 or higher
- pip package manager

### Installation

1. **Clone or download this repository**

2. **Create a virtual environment** (recommended):
   ```bash
   cd photo-manager
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure your photos directory**:
   
   Edit `config.yaml` or set environment variable:
   ```bash
   export PHOTOS_DIR=/path/to/your/photos
   ```

5. **Run the application**:
   ```bash
   python run.py
   ```

6. **Open your browser**:
   Navigate to `http://localhost:5000`

## ⚙️ Configuration

Photo Manager uses a modular configuration system with support for:
- Configuration files (YAML)
- Environment variables
- Command-line arguments

**Precedence**: CLI args > Environment variables > Config file > Defaults

### Configuration Files

- **Main config**: `config.yaml`
- **Modular configs**: `config.d/thumbnails.yaml`, `config.d/scanning.yaml`, `config.d/server.yaml`

### Key Settings

```yaml
# Photos directory
photos_dir: ~/Photos

# Thumbnail settings
thumbnails:
  sizes: [250, 1080]
  quality: 85
  webp_enabled: true

# Scanning
scanning:
  batch_size: 100
  formats: [.jpg, .jpeg, .png, .gif, .webp, .heic]

# Server
server:
  host: 127.0.0.1  # Use 0.0.0.0 for network access
  port: 5000

# Authentication (optional)
auth:
  enabled: false
```

## 📖 Usage

### Scanning Photos

1. Navigate to the **Scan** page
2. Click "Start Scan" to index your photos
3. Monitor progress in real-time
4. Thumbnails are automatically generated during the scan

### Organizing Photos

- **Tags**: Add custom tags to photos for easy organization
- **Search**: Use the search bar to find photos by filename
- **Filters**: Filter by tags, date range, and format
- **Timeline**: Browse photos chronologically

### Views

- **Grid View**: Classic photo grid layout
- **List View**: Detailed list with metadata
- **Timeline View**: Photos grouped by date

## 🎯 Command-Line Options

```bash
# Scan photos on startup
python run.py --scan

# Generate thumbnails on startup
python run.py --generate-thumbnails

# Custom configuration file
python run.py --config /path/to/config.yaml

# Override photos directory
python run.py --photos-dir /path/to/photos

# Enable network access
python run.py --host 0.0.0.0

# Custom port
python run.py --port 8080

# Enable debug mode
python run.py --debug
```

## 🛠️ Development

### Project Structure

```
photo-manager/
├── app/
│   ├── __init__.py          # Flask app factory
│   ├── config.py            # Configuration management
│   ├── models.py            # Database models
│   ├── routes/              # Web routes and API
│   ├── services/            # Business logic
│   ├── static/              # CSS, JavaScript, thumbnails
│   └── templates/           # HTML templates
├── config.yaml              # Main configuration
├── config.d/                # Modular configs
├── requirements.txt         # Python dependencies
└── run.py                   # Application entry point
```

### Database

Photo Manager uses SQLite for simplicity and portability. The database stores:
- Photo metadata (file hash, dimensions, EXIF data)
- Tags and photo-tag relationships
- Background job status
- Library statistics

### Key Technologies

- **Backend**: Flask, SQLAlchemy, Pillow
- **Frontend**: Vanilla JavaScript, Modern CSS
- **Database**: SQLite
- **Image Processing**: Pillow, exifread

## 🔐 Security

### For Local Use

- Authentication is **disabled by default**
- Server binds to `127.0.0.1` (localhost only)

### For Network Access

When exposing Photo Manager on your local network:

1. **Enable authentication**:
   ```yaml
   auth:
     enabled: true
     default_admin_password: your_secure_password
   ```

2. **Use HTTPS** (recommended):
   - Set up a reverse proxy (nginx, Caddy)
   - Use Let's Encrypt for SSL certificates

3. **Or use a VPN**:
   - Tailscale or WireGuard for secure remote access

## 📊 Performance Tips

- **Initial Scan**: Large libraries (10,000+ photos) may take 15-30 minutes on first scan
- **Incremental Scans**: Subsequent scans are much faster (only checks modified files)
- **Thumbnails**: Batch generated and cached; regenerate on file changes
- **Database**: Automatically indexed for fast queries

## 🚧 Roadmap

### Planned Features

- [ ] Video support with FFmpeg
- [ ] Face detection and clustering (ML)
- [ ] Smart albums based on location/date
- [ ] Export/import from Google Photos, Apple Photos
- [ ] Docker containerization
- [ ] Mobile apps (API-first design)

## 🤝 Contributing

Contributions are welcome! This is a proof-of-concept with plans to grow into a private alternative to Immich.

## 📝 License

MIT License - feel free to use this for your personal photo library!

## 🙏 Acknowledgments

- Inspired by [Immich](https://github.com/immich-app/immich)
- Icons by [Font Awesome](https://fontawesome.com/)
- Fonts by [Google Fonts](https://fonts.google.com/)

## 💡 Tips

- **Backup**: Always maintain 3-2-1 backups of your photos
- **Storage**: Use fast SSD for thumbnails, NAS for originals
- **Performance**: Limit initial scan to smaller directories for testing
- **Tags**: Develop a consistent tagging strategy early

---

**Made with ❤️ for privacy-conscious photographers**
