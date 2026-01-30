#!/bin/bash
# Setup script for OpenAI Data Agent

set -e

echo "Setting up OpenAI Data Agent..."

# Create directories
mkdir -p data/memory data/chroma logs

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
source venv/bin/activate

# Install dependencies
echo "Installing dependencies..."
pip install -e . --quiet

# Initialize database
echo "Initializing sample database..."
python data/sample_warehouse/seed_data.py

# Copy environment file if it doesn't exist
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo "Created .env file - please add your OPENAI_API_KEY"
fi

echo ""
echo "Setup complete!"
echo ""
echo "Next steps:"
echo "1. Edit .env and add your OPENAI_API_KEY"
echo "2. Run the CLI: python -m src.interfaces.cli interactive"
echo "3. Or start the API: python -m src.interfaces.cli serve"
echo "4. Or run the Web UI: streamlit run web/app.py"
