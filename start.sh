#!/bin/bash

# Poq Visual Compare Tool - Startup Script
# This script starts both the backend API and frontend website

set -e  # Exit on any error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Function to check if a command exists
command_exists() {
    command -v "$1" >/dev/null 2>&1
}

# Function to check if a port is in use
port_in_use() {
    lsof -i :$1 >/dev/null 2>&1
}

# Function to cleanup background processes on exit
cleanup() {
    print_status "Shutting down services..."
    if [ ! -z "$BACKEND_PID" ]; then
        kill $BACKEND_PID 2>/dev/null || true
        print_status "Backend API stopped"
    fi
    if [ ! -z "$FRONTEND_PID" ]; then
        kill $FRONTEND_PID 2>/dev/null || true
        print_status "Frontend stopped"
    fi
    exit 0
}

# Set up signal handlers
trap cleanup SIGINT SIGTERM

# Check prerequisites
print_status "Checking prerequisites..."

# Check Python
if ! command_exists python3; then
    print_error "Python 3 is not installed. Please install Python 3.11 or higher."
    exit 1
fi

# Check Node.js
if ! command_exists node; then
    print_error "Node.js is not installed. Please install Node.js 18 or higher."
    exit 1
fi

# Check if yarn or npm is available
if command_exists yarn; then
    PACKAGE_MANAGER="yarn"
elif command_exists npm; then
    PACKAGE_MANAGER="npm"
else
    print_error "Neither yarn nor npm is installed. Please install one of them."
    exit 1
fi

print_success "Prerequisites check passed. Using $PACKAGE_MANAGER as package manager."

# Check if ports are available
if port_in_use 8000; then
    print_error "Port 8000 is already in use. Please stop the process using it or change PORT in backend/.env."
    exit 1
fi

if port_in_use 5173; then
    print_warning "Port 5173 is already in use. Frontend may start on a different port."
fi

# Check if backend directory exists
if [ ! -d "backend" ]; then
    print_error "Backend directory not found. Please run this script from the project root."
    exit 1
fi

# Check if frontend directory exists
if [ ! -d "image-compare-ui" ]; then
    print_error "Frontend directory (image-compare-ui) not found. Please run this script from the project root."
    exit 1
fi

# Check if virtual environment exists
if [ ! -d "backend/venv" ]; then
    print_warning "Python virtual environment not found. Creating one..."
    cd backend
    python3 -m venv venv
    cd ..
fi

# Activate virtual environment and install dependencies
print_status "Setting up backend..."
cd backend

# Activate virtual environment
source venv/bin/activate

# Install Python dependencies
if [ ! -f "venv/lib/python*/site-packages/fastapi" ]; then
    print_status "Installing Python dependencies..."
    pip install -r requirements.txt
fi

# Check if .env file exists
if [ ! -f ".env" ]; then
    print_warning "No .env file found in backend directory."
    print_status "Creating .env file with default settings..."
    cat > .env << EOF
# OpenAI API Key (required)
OPENAI_API_KEY=your_openai_api_key_here

# Server configuration (optional)
PORT=8000
HOST=0.0.0.0
EOF
    print_warning "Please edit backend/.env and add your OpenAI API key!"
fi

# Export backend environment variables from .env
print_status "Loading backend environment variables from .env..."
set -a
source .env
set +a
print_status "OPENAI_API_KEY set: ${OPENAI_API_KEY:+yes}"
print_status "GEMINI_API_KEY set: ${GEMINI_API_KEY:+yes}"

# Start backend API
print_status "Starting backend API..."
uvicorn main:app --reload --port 8000 --host 0.0.0.0 &
BACKEND_PID=$!

# Wait a moment for backend to start
sleep 3

# Check if backend started successfully
if ! kill -0 "$BACKEND_PID" 2>/dev/null; then
    print_error "Backend process exited unexpectedly. Check backend logs for details."
    cleanup
    exit 1
fi

if ! port_in_use 8000; then
    print_error "Backend API failed to start on port 8000"
    cleanup
    exit 1
fi

if ! command_exists curl; then
    print_warning "curl is not installed; skipping backend health check."
else
    if ! curl --silent --fail http://127.0.0.1:8000/health >/dev/null 2>&1; then
        print_error "Backend started but health check failed. Check backend logs for import errors or missing dependencies."
        cleanup
        exit 1
    fi
fi

print_success "Backend API started successfully on http://localhost:8000"

# Go back to project root
cd ..

# Setup frontend
print_status "Setting up frontend..."
cd image-compare-ui

# Install Node.js dependencies
if [ ! -d "node_modules" ]; then
    print_status "Installing Node.js dependencies..."
    $PACKAGE_MANAGER install
fi

# Start frontend
print_status "Starting frontend..."
$PACKAGE_MANAGER dev &
FRONTEND_PID=$!

# Wait a moment for frontend to start
sleep 5

# Check if frontend started successfully
if ! port_in_use 5173; then
    print_warning "Frontend might not have started properly. Check the output above."
else
    print_success "Frontend started successfully on http://localhost:5173"
fi

# Go back to project root
cd ..

# Display final status
echo ""
print_success "🎉 Poq Visual Compare Tool is now running!"
echo ""
echo -e "${GREEN}Services:${NC}"
echo -e "  📡 Backend API:  ${GREEN}http://localhost:8000${NC}"
echo -e "  🌐 Frontend:     ${GREEN}http://localhost:5173${NC}"
echo -e "  📚 API Docs:     ${GREEN}http://localhost:8000/docs${NC}"
echo ""
echo -e "${YELLOW}Press Ctrl+C to stop all services${NC}"
echo ""

# Wait for user to stop the services
wait 