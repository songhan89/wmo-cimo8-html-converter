import os
import json
import subprocess
import re
from pathlib import Path
from collections import defaultdict

# Configuration
BASE_DIR = Path(__file__).resolve().parent.parent
RESOURCES_DIR = BASE_DIR / "resources"
OUTPUT_DIR = BASE_DIR / "wmo-reader/src/data"
IMAGES_OUTPUT_DIR = BASE_DIR / "wmo-reader/public/assets/images"

# Ensure output directories exist
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
IMAGES_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

def parse_filename(filename):
    """
    Parse filename like '01_11-Meteorological-observations.pdf' or '07_Annex-1A-...'
    Returns: (order, chapter_section_id, clean_title)
    """
    stem = Path(filename).stem
    
    # Match pattern: NN_SS-Title or NN_Annex-Title
    match = re.match(r'^(\d+)_(\d+)?-?(.+)$', stem)
    if not match:
        # Fallback for weird names
        return (999, stem, stem.replace('-', ' ').replace('_', ' '))
    
    order = int(match.group(1))
    section_part = match.group(2)  # Could be None for Annexes
    title_part = match.group(3)
    
    # Clean up the title
    clean_title = title_part.replace('-', ' ').strip()
    # Capitalize first letter, keep rest
    if clean_title:
        clean_title = clean_title[0].upper() + clean_title[1:]
    
    # Determine section ID (e.g., "1.1" or "Annex 1A")
    if section_part:
        # It's a numbered section like 01_11 -> 1.1
        chapter_num = int(section_part[0]) if len(section_part) >= 1 else order
        section_num = int(section_part[1:]) if len(section_part) > 1 else 0
        if section_num > 0:
            section_id = f"{chapter_num}.{section_num}"
        else:
            section_id = f"{chapter_num}"
    else:
        # It's an Annex or special section
        section_id = clean_title.split()[0] if clean_title else "Other"
    
    return (order, section_id, clean_title)


def process_pdf(pdf_path, volume_id, chapter_id):
    print(f"Processing {pdf_path.name}...")
    
    # 1. Extract Text
    try:
        text = subprocess.check_output(['pdftotext', '-layout', str(pdf_path), '-']).decode('utf-8')
    except subprocess.CalledProcessError as e:
        print(f"Error extracting text from {pdf_path}: {e}")
        text = ""

    # 2. Extract Images
    chapter_img_dir = IMAGES_OUTPUT_DIR / volume_id / chapter_id
    chapter_img_dir.mkdir(parents=True, exist_ok=True)
    
    img_prefix = chapter_img_dir / "img"
    
    try:
        subprocess.run(['pdfimages', '-all', str(pdf_path), str(img_prefix)], check=True, capture_output=True)
    except subprocess.CalledProcessError as e:
        print(f"Error extracting images from {pdf_path}: {e}")

    # Get list of generated images - use relative path from public folder
    images = []
    if chapter_img_dir.exists():
        for img_file in sorted(chapter_img_dir.iterdir()):
            if img_file.is_file() and img_file.suffix.lower() in ['.jpg', '.jpeg', '.png', '.gif', '.webp']:
                # Use path from public folder root (Vite serves public/ at /)
                rel_path = f"/assets/images/{volume_id}/{chapter_id}/{img_file.name}"
                images.append(rel_path)

    return {
        "id": chapter_id,
        "content": text,
        "images": images
    }

def extract_volume_title(folder_name):
    """Extract a clean volume title from folder name"""
    # Remove the date prefix like "WMO-8-vI-2024_en-"
    match = re.search(r'Volume\s+[IVX]+\s*[–-]\s*(.+)$', folder_name)
    if match:
        return match.group(1).strip()
    return folder_name

def main():
    volumes_data = []
    
    volume_dirs = sorted([d for d in RESOURCES_DIR.iterdir() if d.is_dir()])
    
    for vol_dir in volume_dirs:
        vol_name = vol_dir.name
        
        # Determine Volume ID and number - check longer matches first!
        if "Volume III" in vol_name: 
            vol_id = "vol3"
            vol_num = "III"
        elif "Volume II" in vol_name: 
            vol_id = "vol2"
            vol_num = "II"
        elif "Volume I " in vol_name or "Volume I–" in vol_name: 
            vol_id = "vol1"
            vol_num = "I"
        elif "Volume IV" in vol_name: 
            vol_id = "vol4"
            vol_num = "IV"
        elif "Volume V" in vol_name: 
            vol_id = "vol5"
            vol_num = "V"
        else: 
            vol_id = "other"
            vol_num = "?"
            
        print(f"Processing Volume {vol_num}: {vol_name}")
        
        # Group sections by chapter
        chapters_dict = defaultdict(list)
        pdf_files = list(vol_dir.glob("*.pdf"))
        
        for pdf_file in pdf_files:
            order, section_id, clean_title = parse_filename(pdf_file.name)
            
            # Determine chapter number (first part of section_id or 0 for annexes)
            if section_id and section_id[0].isdigit():
                chapter_num = int(section_id.split('.')[0])
            else:
                chapter_num = 999  # Annexes and references go at the end
            
            chapter_id_for_images = pdf_file.stem.split('-')[0]
            section_data = process_pdf(pdf_file, vol_id, chapter_id_for_images)
            section_data["sectionId"] = section_id
            section_data["title"] = clean_title
            section_data["order"] = order
            
            chapters_dict[chapter_num].append(section_data)
        
        # Build chapters array with sections
        chapters = []
        for chapter_num in sorted(chapters_dict.keys()):
            sections = sorted(chapters_dict[chapter_num], key=lambda x: x["order"])
            
            # Determine chapter title from first section or use generic
            if chapter_num < 999:
                chapter_title = f"Chapter {chapter_num}"
            else:
                chapter_title = "Annexes & References"
            
            chapters.append({
                "chapterNum": chapter_num,
                "chapterTitle": chapter_title,
                "sections": sections
            })
        
        volumes_data.append({
            "volumeId": vol_id,
            "volumeNum": vol_num,
            "volumeTitle": extract_volume_title(vol_name),
            "chapters": chapters
        })

    # Save to JSON
    output_path = OUTPUT_DIR / "cimo_guide.json"
    with open(output_path, "w") as f:
        json.dump(volumes_data, f, indent=2)

    print(f"Done! Data saved to {output_path}")

if __name__ == "__main__":
    main()
