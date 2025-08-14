# R34L Backend API

A comprehensive FastAPI-based backend system for real-time system monitoring, log management, and intelligent automation.

## ✨ Features

### 🔐 Authentication & User Management

- JWT-based authentication with secure cookie handling
- User registration, login, and password reset
- Profile management with picture upload
- Email verification system

### 📊 System Monitoring

- Real-time system metrics collection (CPU, Memory, Disk, Battery)
- Cross-platform hardware monitoring
- User-specific performance tracking
- Automated metric storage and retrieval

### 📝 Intelligent Log Management

- Automated log processing and normalization
- Duplicate detection and intelligent deduplication
- Error severity classification
- Command suggestion for automated fixes
- Status tracking (pending, resolved, critical, declined)

### ⚡ Real-time Alerts & Communication

- WebSocket-based real-time notifications
- CPU usage alerts with process management options
- Critical command suggestions requiring user approval
- Personalized alert system per user

### 🤖 AI-Powered Chatbot

- Intelligent conversation handling with context awareness
- Multi-modal support (text and audio responses)
- Conversation history management
- Azure OpenAI integration

### 🔊 Text-to-Speech (L34H)

- Azure Cognitive Services integration
- Multiple voice options and languages
- Real-time audio synthesis
- Base64 audio streaming

## 🛠️ Technology Stack

- **Backend Framework**: FastAPI
- **Database**: PostgreSQL with SQLAlchemy ORM
- **Authentication**: JWT with bcrypt password hashing
- **Real-time Communication**: WebSockets
- **AI Services**: Azure OpenAI
- **Speech Services**: Azure Cognitive Services
- **Email**: SMTP with HTML templates
- **Migrations**: Alembic

## 📋 Prerequisites

- Python 3.10 or higher
- PostgreSQL database
- Azure account (for AI and Speech services)
- SMTP email service

## � Installation

### 1. Clone the Repository

```bash
git clone https://github.com/Summit-Holdings/R34L.git
cd r34l-backend
```

### 2. Create Virtual Environment

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Environment Configuration

Create a `.env` file in the root directory with the following variables:

```env
# Database Configuration
DATABASE_URL=postgresql://username:password@localhost:5432/database_name

# JWT Configuration
SECRET_KEY=your-super-secret-jwt-key-here
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# Email Configuration
SMTP_SERVER=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=your-email@gmail.com
SMTP_PASSWORD=your-app-password

# Azure OpenAI Configuration
AZURE_API_KEY=your-azure-openai-api-key
AZURE_VERSION=2024-02-15-preview
AZURE_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_AI_ENDPOINT=https://your-ai-resource.services.ai.azure.com/models

# Azure Speech Services
AZURE_SPEECH_KEY=your-azure-speech-key
AZURE_SPEECH_REGION=your-azure-region

# Frontend Configuration
FRONTEND_URL=http://localhost:1212
```

### 5. Database Setup

```bash
# Run database migrations
alembic upgrade head
```

### 6. Start the Application

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

## 📡 API Access

Once running, access the API documentation at:

- **Interactive API Docs**: http://localhost:8000/docs
- **Alternative Docs**: http://localhost:8000/redoc

## 🔧 Configuration Details

### Database Setup

1. Create a PostgreSQL database
2. Update the `DATABASE_URL` in your `.env` file
3. Run migrations with `alembic upgrade head`

### Azure Services Setup

1. **Azure OpenAI**: Create an Azure OpenAI resource and get your endpoint and API key
2. **Azure Speech**: Create a Speech service and get your key and region
3. **Azure AI**: Create an AI services resource for the inference endpoint

### Email Configuration

1. For Gmail: Use app-specific passwords
2. For other providers: Use your SMTP credentials
3. Ensure SMTP settings match your email provider

### Security Configuration

1. Generate a strong `SECRET_KEY` for JWT signing
2. Set appropriate token expiration times
3. Configure CORS origins for your frontend

## 📁 Project Structure

```
r34l-backend/
├── main.py                    # Application entry point
├── requirements.txt           # Dependencies
├── alembic.ini               # Database migration config
├── .env                      # Environment variables (create this)
├── database/                 # Database configuration
├── models/                   # Data models
├── routes/                   # API endpoints
├── utils/                    # Utilities (JWT, email)
├── templates/                # Email templates
├── static/                   # Static files
├── alembic/                  # Database migrations
└── websocket_manager.py      # WebSocket handling
```

## 🚀 Deployment

### Production Deployment

1. Set up a production PostgreSQL database
2. Configure all environment variables
3. Use a production WSGI server like Gunicorn
4. Set up reverse proxy with Nginx
5. Enable HTTPS with SSL certificates

### Docker Deployment

```bash
# Build and run with Docker
docker build -t r34l-backend .
docker run -p 8000:8000 --env-file .env r34l-backend
```

## 🧪 Development

### Running in Development Mode

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### Database Migrations

```bash
# Create new migration
alembic revision --autogenerate -m "description"

# Apply migrations
alembic upgrade head
```

## 📄 License

This project is licensed under the MIT License.

---

**Built by Itechnolabs**
