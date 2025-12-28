#!/bin/bash

# WMO CIMO Guide 8 - Content Update Script
# This script automates the process of updating the guide content from new PDFs

set -e  # Exit on error

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Project directories
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RESOURCES_DIR="$PROJECT_DIR/resources"
SCRIPTS_DIR="$PROJECT_DIR/scripts"
WMO_READER_DIR="$PROJECT_DIR/wmo-reader"
VENV_DIR="$PROJECT_DIR/venv"

echo -e "${BLUE}╔════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║   WMO CIMO Guide 8 - Content Update Script    ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════════════╝${NC}"
echo ""

# Step 1: Check for PDFs
echo -e "${YELLOW}[1/6]${NC} Checking for PDF files..."
PDF_COUNT=$(find "$RESOURCES_DIR" -name "*.pdf" -type f | wc -l | tr -d ' ')

if [ "$PDF_COUNT" -eq 0 ]; then
    echo -e "${RED}✗ No PDF files found in $RESOURCES_DIR${NC}"
    echo -e "${YELLOW}Please add PDF files to the resources directory first.${NC}"
    exit 1
fi

echo -e "${GREEN}✓ Found $PDF_COUNT PDF file(s)${NC}"
echo ""

# Step 2: Check/setup virtual environment
echo -e "${YELLOW}[2/6]${NC} Setting up Python environment..."

if [ ! -d "$VENV_DIR" ]; then
    echo "Creating virtual environment..."
    python3 -m venv "$VENV_DIR"
fi

# Activate virtual environment
source "$VENV_DIR/bin/activate"

# Install/upgrade dependencies
echo "Installing dependencies..."
pip install -q --upgrade pip
pip install -q pdfplumber pillow

echo -e "${GREEN}✓ Python environment ready${NC}"
echo ""

# Step 3: Backup existing data
echo -e "${YELLOW}[3/6]${NC} Backing up existing data..."
BACKUP_DIR="$PROJECT_DIR/backups/$(date +%Y%m%d_%H%M%S)"
mkdir -p "$BACKUP_DIR"

if [ -f "$WMO_READER_DIR/src/data/cimo_guide.json" ]; then
    cp "$WMO_READER_DIR/src/data/cimo_guide.json" "$BACKUP_DIR/"
    echo -e "${GREEN}✓ Backup created at $BACKUP_DIR${NC}"
else
    echo -e "${YELLOW}⚠ No existing data to backup${NC}"
fi
echo ""

# Step 4: Process PDFs
echo -e "${YELLOW}[4/6]${NC} Processing PDF files..."
echo "This may take 5-15 minutes depending on PDF sizes..."
echo ""

python "$SCRIPTS_DIR/process_volumes.py"

if [ $? -eq 0 ]; then
    echo ""
    echo -e "${GREEN}✓ PDF processing completed${NC}"
else
    echo ""
    echo -e "${RED}✗ PDF processing failed${NC}"
    echo -e "${YELLOW}Check the error messages above for details.${NC}"
    exit 1
fi
echo ""

# Step 5: Copy original PDFs to public resources
echo -e "${YELLOW}[5/6]${NC} Copying PDFs to public resources..."
mkdir -p "$WMO_READER_DIR/public/resources"

cp "$RESOURCES_DIR"/*.pdf "$WMO_READER_DIR/public/resources/" 2>/dev/null || {
    echo -e "${YELLOW}⚠ No PDFs to copy (may already be in place)${NC}"
}

echo -e "${GREEN}✓ PDFs copied to public directory${NC}"
echo ""

# Step 6: Verify output
echo -e "${YELLOW}[6/6]${NC} Verifying output..."

# Check if JSON was created
if [ -f "$WMO_READER_DIR/src/data/cimo_guide.json" ]; then
    FILE_SIZE=$(du -h "$WMO_READER_DIR/src/data/cimo_guide.json" | cut -f1)
    echo -e "${GREEN}✓ Generated cimo_guide.json ($FILE_SIZE)${NC}"
else
    echo -e "${RED}✗ Failed to generate cimo_guide.json${NC}"
    exit 1
fi

# Count volumes
VOLUME_COUNT=$(grep -c '"volumeId"' "$WMO_READER_DIR/src/data/cimo_guide.json" || echo "0")
echo -e "${GREEN}✓ Processed $VOLUME_COUNT volume(s)${NC}"

# Count images
IMAGE_COUNT=$(find "$WMO_READER_DIR/public/assets/images" -name "*.png" 2>/dev/null | wc -l | tr -d ' ')
echo -e "${GREEN}✓ Extracted $IMAGE_COUNT image(s)${NC}"
echo ""

# Deactivate virtual environment
deactivate

# Success message
echo -e "${GREEN}╔════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║            Update Complete! ✓                  ║${NC}"
echo -e "${GREEN}╚════════════════════════════════════════════════╝${NC}"
echo ""
echo -e "${BLUE}Next steps:${NC}"
echo "1. Review the generated content:"
echo "   cat $WMO_READER_DIR/src/data/cimo_guide.json | head -n 50"
echo ""
echo "2. Test the application:"
echo "   cd $WMO_READER_DIR"
echo "   npm run dev"
echo ""
echo "3. If PDF filenames changed, update the mapping in:"
echo "   $WMO_READER_DIR/src/components/ContentReader.jsx"
echo ""
echo -e "${YELLOW}Backup location:${NC} $BACKUP_DIR"
echo ""
