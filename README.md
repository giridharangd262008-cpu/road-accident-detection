# Road Accident Detection System

An AI-powered road accident detection system using YOLOv8, FastAPI, MySQL, and a web dashboard. The system accepts video and image uploads, processes them with computer vision, and provides real-time alerts through a responsive web interface.

## Features

- **AI-Powered Detection**: Uses YOLOv8 for accurate accident detection
- **Real-Time Alerts**: Server-Sent Events (SSE) for instant notifications
- **Video Processing**: Frame-by-frame analysis with configurable sampling
- **Web Dashboard**: Responsive dashboard with incident management
- **MySQL Storage**: Persistent storage of incidents and detections
- **Fallback Support**: Falls back to general object detection if fine-tuned model unavailable

## Tech Stack

- **Backend**: Python 3.10+, FastAPI, SQLAlchemy
- **Computer Vision**: YOLOv8 (Ultralytics)
- **Database**: MySQL 8.0+
- **Frontend**: HTML5, CSS3, Vanilla JavaScript
- **Media Processing**: OpenCV, Pillow

## Project Structure

```
road-accident-detection/
├── app/
│   ├── main.py                    # FastAPI application entry point
│   ├── api/
│   │   ├── __init__.py
│   │   ├── upload.py             # Upload endpoints
│   │   ├── incidents.py          # Incident CRUD endpoints
│   │   └── alerts.py            # Alert endpoints + SSE
│   ├── core/
│   │   ├── config.py             # Configuration management
│   │   ├── detector.py          # YOLOv8 inference
│   │   ├── processor.py         # Video frame extraction
│   │   └── sse.py               # Server-Sent Events
│   ├── db/
│   │   ├── models.py            # SQLAlchemy models
│   │   └── database.py         # DB connection management
│   ├── static/
│   │   ├── css/
│   │   │   └── styles.css
│   │   └── js/
│   │       ├── upload.js
│   │       └── dashboard.js
│   ├── templates/
│   │   ├── upload.html
│   │   └── dashboard.html
│   └── media/
│       ├── uploads/               # Raw user uploads
│       └── processed/             # Annotated output
├── models/                         # YOLOv8 model weights
├── tests/
│   ├── test_detector.py
│   └── test_processor.py
├── config.yaml                     # Application configuration
├── requirements.txt                # Python dependencies
├── .env.example                    # Environment variables template
└── README.md
```

## Prerequisites

- Python 3.10 or higher
- MySQL 8.0 or higher
- Git (for cloning repository)
- At least 4GB RAM (for YOLOv8 inference)

## Installation & Setup

### 1. Clone the Repository

```bash
git clone <repository-url>
cd road-accident-detection
```

### 2. Create Virtual Environment

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# Linux/Mac
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Setup MySQL Database

```sql
-- Login to MySQL as root
mysql -u root -p

-- Create database and user
CREATE DATABASE accident_detection CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'accident_user'@'localhost' IDENTIFIED BY 'your_secure_password';
GRANT ALL PRIVILEGES ON accident_detection.* TO 'accident_user'@'localhost';
FLUSH PRIVILEGES;
EXIT;
```

### 5. Configure Environment

Copy the example environment file and update with your settings:

```bash
cp .env.example .env
```

Edit `.env` file:

```env
# Database Configuration
DB_HOST=localhost
DB_PORT=3306
DB_USER=accident_user
DB_PASSWORD=your_secure_password
DB_NAME=accident_detection

# Model Configuration
MODEL_PATH=models/accident_yolov8.pt
FALLBACK_MODEL_PATH=models/yolov8n.pt
CONFIDENCE_THRESHOLD=0.65

# Application Configuration
DEBUG=True
HOST=0.0.0.0
PORT=8000
```

### 6. Download YOLOv8 Model

**Option A: Fine-tuned Model (Recommended)**
- Download a YOLOv8 model fine-tuned on accident detection datasets
- Place the weights file at `models/accident_yolov8.pt`
- See "Model Fine-Tuning Guide" section below

**Option B: Default Model (Fallback)**
- The system will automatically download YOLOv8n if no fine-tuned model is available
- Detection will use general object detection heuristics

### 7. Initialize Database

The database tables will be created automatically when you first run the application.

### 8. Run the Application

```bash
cd app
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

Or from the project root:

```bash
python -m uvicorn app.main:app --reload
```

### 9. Access the Application

- **Dashboard**: http://localhost:8000/
- **Upload Page**: http://localhost:8000/upload
- **API Documentation**: http://localhost:8000/docs

## Usage Guide

### Uploading Media

1. Navigate to the Upload page
2. Drag and drop or click to select a video/image file
3. Supported formats:
   - Videos: .mp4, .avi, .mov (max 500MB)
   - Images: .jpg, .jpeg, .png (max 20MB)
4. Click "Upload and Process"
5. Monitor progress through the status display

### Viewing Incidents

1. Go to the Dashboard
2. View all detected incidents in the table
3. Filter by status (pending/confirmed/dismissed)
4. Sort by date or confidence
5. Click "View" to see detailed information and annotated media

### Managing Alerts

1. Click the "Alerts" button in the navigation bar
2. View recent unread alerts
3. Click on an alert to view the incident
4. Mark alerts as read individually or all at once

## API Endpoints

### Upload
- `POST /api/upload` - Upload media file for processing
- `GET /api/upload/{upload_id}` - Check upload/processing status

### Incidents
- `GET /api/incidents` - List incidents (paginated, filterable)
- `GET /api/incidents/{id}` - Get incident details
- `PATCH /api/incidents/{id}` - Update incident status
- `DELETE /api/incidents/{id}` - Delete incident
- `GET /api/incidents/stats/summary` - Get statistics

### Alerts
- `GET /api/alerts` - List alerts
- `GET /api/alerts/{id}` - Get alert details
- `PATCH /api/alerts/{id}/read` - Mark as read
- `GET /api/alerts/stream` - SSE stream for real-time alerts

### Health Check
- `GET /health` - System health status

## Model Fine-Tuning Guide

### Option A: Fine-tune YOLOv8 on Accident Dataset

1. **Download Dataset**
   - Visit [Roboflow Universe](https://universe.roboflow.com/)
   - Search for "Road Accident Detection" dataset
   - Export in YOLOv8 format

2. **Prepare Dataset**
   ```bash
   # Dataset structure should be:
   dataset/
   ├── data.yaml              # YOLOv8 config
   ├── train/
   │   ├── images/
   │   └── labels/
   └── valid/
       ├── images/
       └── labels/
   ```

3. **Train Model**
   ```bash
   yolo task=detect mode=train model=yolov8n.pt \
        data=dataset/data.yaml epochs=50 imgsz=640
   ```

4. **Export Weights**
   ```bash
   # Best weights saved to runs/detect/train/weights/best.pt
   cp runs/detect/train/weights/best.pt models/accident_yolov8.pt
   ```

5. **Update Configuration**
   - Set `MODEL_PATH=models/accident_yolov8.pt` in `.env`
   - Restart the application

### Option B: Use Pre-trained Model

If you don't have a fine-tuned model, the system will:
1. Use the general YOLOv8n model
2. Apply heuristic rules to detect potential accidents:
   - Vehicle proximity analysis
   - Bounding box overlap detection
   - Abnormal clustering patterns

## Configuration Options

Edit `config.yaml` or `.env` to customize:

| Parameter | Description | Default |
|-----------|-------------|---------|
| `CONFIDENCE_THRESHOLD` | Detection confidence threshold | 0.65 |
| `FRAME_SAMPLING_RATE` | Process every Nth frame | 5 |
| `ACCIDENT_COOLDOWN` | Seconds between alerts for same source | 30 |
| `MAX_FILE_SIZE` | Maximum upload size in bytes | 500MB |
| `IMG_SIZE` | YOLOv8 input image size | 640 |

## Testing

Run unit tests:

```bash
pytest tests/ -v
```

Run with coverage:

```bash
pytest tests/ --cov=app --cov-report=html
```

## Troubleshooting

### Database Connection Error
- Verify MySQL is running: `systemctl status mysql` (Linux) or check Services (Windows)
- Check credentials in `.env`
- Ensure database exists: `SHOW DATABASES;` in MySQL

### Model Loading Error
- Check model path in configuration
- Ensure model file exists
- System will fallback to general YOLOv8 if fine-tuned model unavailable

### Upload Fails
- Check file size (max 500MB for videos, 20MB for images)
- Verify file format is supported
- Check `app/media/uploads/` directory permissions

### No Real-Time Alerts
- Check browser console for SSE connection errors
- Verify `/api/alerts/stream` endpoint is accessible
- Ensure EventSource is supported in your browser

## Performance Optimization

1. **Video Processing**
   - Increase `FRAME_SAMPLING_RATE` to skip more frames
   - Reduce `MAX_FRAMES_PER_VIDEO` limit
   - Use GPU acceleration if available (set `DEVICE=cuda`)

2. **Database**
   - Add indexes on frequently queried columns
   - Use connection pooling (already configured)
   - Consider MySQL query cache

3. **Model Inference**
   - Use smaller YOLOv8 variant (nano vs small)
   - Reduce input image size (`IMG_SIZE`)
   - Enable half-precision inference

## Security Considerations

1. **File Uploads**
   - Validate file types by checking magic bytes
   - Generate unique filenames to prevent path traversal
   - Store uploads outside web root

2. **API Security**
   - Add authentication for production use
   - Validate all inputs
   - Use prepared statements (SQLAlchemy ORM handles this)

3. **Production Deployment**
   - Set `DEBUG=False`
   - Use HTTPS with SSL certificates
   - Configure CORS appropriately
   - Add rate limiting

## Future Enhancements

- [ ] Add user authentication and authorization
- [ ] Implement Celery for background task processing
- [ ] Add email/SMS notifications for critical alerts
- [ ] Support for live camera feeds
- [ ] Export incident reports as PDF
- [ ] Add map integration for accident locations
- [ ] Implement model versioning and A/B testing

## License

MIT License

## Contributing

1. Fork the repository
2. Create a feature branch
3. Commit your changes
4. Push to the branch
5. Create a Pull Request

## Support

For issues and questions:
- Open an issue on the repository
- Check the troubleshooting section above
- Review the API documentation at `/docs`

---

**Note**: This system is for educational and research purposes. For production use in safety-critical applications, additional validation, testing, and certification would be required.
