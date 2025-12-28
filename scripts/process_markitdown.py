#!/usr/bin/env python3
"""
Process WMO CIMO Guide 8 PDFs using MarkItDown for text + pdfplumber for images.
Hybrid approach for best text quality while preserving figures and equations.
"""

import os
import json
import re
import shutil
from pathlib import Path
from collections import defaultdict
import markdown

from markitdown import MarkItDown
import pdfplumber
from PIL import Image

# Configuration
BASE_DIR = Path(__file__).resolve().parent.parent
RESOURCES_DIR = BASE_DIR / "resources"
OUTPUT_DIR = BASE_DIR / "wmo-reader/src/data"
IMAGES_OUTPUT_DIR = BASE_DIR / "wmo-reader/public/assets/images"
PDFS_OUTPUT_DIR = BASE_DIR / "wmo-reader/public/pdfs"

# Ensure output directories exist
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
IMAGES_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
PDFS_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Volume info mapping - ordered by length for correct matching
VOLUME_PATTERNS = [
    ('Volume III', {'id': 'vol3', 'num': 'III'}),
    ('Volume II', {'id': 'vol2', 'num': 'II'}),
    ('Volume IV', {'id': 'vol4', 'num': 'IV'}),
    ('Volume V', {'id': 'vol5', 'num': 'V'}),
    ('Volume I', {'id': 'vol1', 'num': 'I'}),
]


def extract_volume_metadata(filename):
    """Extract volume ID, number, title, and version from filename."""
    for vol_key, vol_data in VOLUME_PATTERNS:
        if vol_key in filename:
            year_match = re.search(r'(\d{4})', filename)
            version = year_match.group(1) if year_match else "Unknown"
            
            title_match = re.search(rf'{re.escape(vol_key)}\s*[–\-]\s*(.+?)(?:\.pdf)?$', filename)
            title = title_match.group(1).strip() if title_match else vol_key
            
            return {
                'volumeId': vol_data['id'],
                'volumeNum': vol_data['num'],
                'volumeTitle': title,
                'version': version
            }
    
    return {'volumeId': 'other', 'volumeNum': '?', 'volumeTitle': filename, 'version': 'Unknown'}


def find_toc_end(md_text):
    """
    Find where the Table of Contents ends and actual content begins.
    Uses a two-pass approach: first identify TOC entries, then find where content starts.
    """
    # Strategy: Look for section IDs (like "1.1") that appear multiple times
    # The first occurrences are in TOC (with dots), later ones are in content (with text)
    
    section_occurrences = {}
    section_pattern = r'^(\d+\.\d+)\s+([^\n]+)'
    
    for m in re.finditer(section_pattern, md_text, re.MULTILINE):
        section_id = m.group(1)
        line = m.group(0)
        
        if section_id not in section_occurrences:
            section_occurrences[section_id] = []
        
        section_occurrences[section_id].append({
            'pos': m.start(),
            'line': line,
            'has_dots': '...' in line,
            'has_page_num': bool(re.search(r'\s+\d+\s*$', line))
        })
    
    # Find the transition point where sections stop having dots/page numbers
    # Look for "1.1" - it should appear in TOC and then again in content
    if '1.1' in section_occurrences and len(section_occurrences['1.1']) >= 2:
        # Find first occurrence without dots (actual content)
        for occ in section_occurrences['1.1']:
            if not occ['has_dots'] and not occ['has_page_num']:
                print(f"  Found content start at position {occ['pos']} (section 1.1)")
                return occ['pos']
    
    # Fallback: Look for common markers that appear after TOC
    fallback_patterns = [
        r'CHAPTER\s+1\s*\.\s*[A-Z][A-Z\s]+\n{2,}',  # Chapter heading followed by blank lines
        r'FOREWORD\n{2,}',
        r'PREFACE\n{2,}',
        r'^\d+\.\d+\s+[A-Z][a-z]+\n\n[A-Z]',  # Section heading followed by paragraph
    ]
    
    for pattern in fallback_patterns:
        match = re.search(pattern, md_text, re.MULTILINE)
        if match and match.start() < len(md_text) // 3:
            print(f"  Found content start using fallback pattern at position {match.start()}")
            return match.start()
    
    # Last resort: assume content starts at 20% of document
    fallback_pos = int(len(md_text) * 0.2)
    print(f"  Using fallback content start at 20% ({fallback_pos})")
    return fallback_pos


def extract_toc_from_markdown(md_text):
    """Extract table of contents structure from markdown text using two-pass approach."""
    chapters = {}
    
    # PASS 1: Find where TOC ends and content begins
    content_start = find_toc_end(md_text)
    content_text = md_text[content_start:]
    
    print(f"  TOC ends at position {content_start}, content length: {len(content_text)}")
    
    # PASS 2: Extract chapters and sections from content area only
    
    # Find CHAPTER headings in content area
    chapter_pattern = r'CHAPTER\s+(\d+)\s*[.\s]+\s*([A-Z][A-Z\s,\-]+)'
    for m in re.finditer(chapter_pattern, content_text):
        chap_num = int(m.group(1))
        chap_title = m.group(2).strip().title()
        if chap_num not in chapters:
            chapters[chap_num] = {
                'num': chap_num,
                'title': chap_title,
                'sections': [],
                'start_pos': content_start + m.start()
            }
    
    # Find section headings - only from content area
    # Match patterns like "1.1  General" or "1.1.1  Title" but NOT with dots or trailing numbers
    section_pattern = r'^(\d+\.\d+(?:\.\d+)*)\s+([A-Z][^\n]{3,100}?)$'
    
    for m in re.finditer(section_pattern, content_text, re.MULTILINE):
        line = m.group(0)
        section_id = m.group(1)
        section_title = m.group(2).strip()
        
        # Skip if it looks like a TOC entry
        if '...' in line or re.search(r'\.\s*\.\s*\.', line):
            continue
        if re.search(r'\s+\d+\s*$', section_title):  # Ends with page number
            continue
        if len(section_title) < 3:
            continue
        
        # Extract chapter number
        chap_num = int(section_id.split('.')[0])
        
        # Create chapter if it doesn't exist
        if chap_num not in chapters:
            chapters[chap_num] = {
                'num': chap_num,
                'title': f'Chapter {chap_num}',
                'sections': [],
                'start_pos': content_start + m.start()
            }
        
        # Avoid duplicates
        existing_ids = [s['id'] for s in chapters[chap_num]['sections']]
        if section_id not in existing_ids:
            chapters[chap_num]['sections'].append({
                'id': section_id,
                'title': section_title[:60],
                'level': section_id.count('.') + 1,
                'start_pos': content_start + m.start(),
                'end_pos': None
            })
    
    # Calculate end positions for each section
    for chap_num in chapters:
        sections = chapters[chap_num]['sections']
        for i, section in enumerate(sections):
            if i + 1 < len(sections):
                section['end_pos'] = sections[i + 1]['start_pos']
            else:
                # End at next chapter or end of document
                next_chap = chap_num + 1
                if next_chap in chapters:
                    section['end_pos'] = chapters[next_chap]['start_pos']
                else:
                    section['end_pos'] = len(md_text)
    
    return chapters


def extract_section_content_md(md_text, section):
    """Extract content for a section from markdown text."""
    start = section['start_pos']
    end = section['end_pos'] or len(md_text)
    
    content = md_text[start:end].strip()
    
    # Convert markdown to HTML
    html = markdown.markdown(content, extensions=['tables', 'fenced_code'])
    
    return html


def extract_images_from_pdf(pdf_path, vol_id):
    """Extract all images from PDF using pdfplumber."""
    images_by_page = {}
    img_dir = IMAGES_OUTPUT_DIR / vol_id
    img_dir.mkdir(parents=True, exist_ok=True)
    
    try:
        with pdfplumber.open(pdf_path) as pdf:
            for page_num, page in enumerate(pdf.pages, 1):
                page_images = []
                
                try:
                    for img_idx, img in enumerate(page.images):
                        if img.get('width', 0) < 50 or img.get('height', 0) < 50:
                            continue
                        
                        x0, top, x1, bottom = img['x0'], img['top'], img['x1'], img['bottom']
                        
                        try:
                            page_img = page.to_image(resolution=150)
                            scale = 150 / 72
                            crop_box = (
                                int(x0 * scale),
                                int(top * scale),
                                int(x1 * scale),
                                int(bottom * scale)
                            )
                            
                            pil_img = page_img.original
                            if crop_box[2] > crop_box[0] and crop_box[3] > crop_box[1]:
                                cropped_img = pil_img.crop(crop_box)
                                if cropped_img.width > 50 and cropped_img.height > 50:
                                    img_filename = f"p{page_num:03d}_img{img_idx:03d}.png"
                                    img_path = img_dir / img_filename
                                    
                                    if cropped_img.mode == 'RGBA':
                                        bg = Image.new('RGB', cropped_img.size, (255, 255, 255))
                                        bg.paste(cropped_img, mask=cropped_img.split()[3])
                                        cropped_img = bg
                                    
                                    cropped_img.save(str(img_path), 'PNG')
                                    page_images.append({
                                        'filename': img_filename,
                                        'path': f"/assets/images/{vol_id}/{img_filename}",
                                        'page': page_num
                                    })
                        except Exception as e:
                            pass
                except Exception as e:
                    pass
                
                if page_images:
                    images_by_page[page_num] = page_images
    except Exception as e:
        print(f"  Error extracting images: {e}")
    
    return images_by_page


def process_volume(pdf_path):
    """Process a complete volume PDF."""
    print(f"\nProcessing: {pdf_path.name}")
    
    # Extract metadata
    metadata = extract_volume_metadata(pdf_path.name)
    vol_id = metadata['volumeId']
    
    # Copy PDF to public folder
    dest_pdf = PDFS_OUTPUT_DIR / f"{vol_id}.pdf"
    shutil.copy2(pdf_path, dest_pdf)
    metadata['pdfPath'] = f"/pdfs/{vol_id}.pdf"
    
    # Convert PDF to Markdown using MarkItDown
    print("  Converting to Markdown...")
    md = MarkItDown()
    result = md.convert(str(pdf_path))
    md_text = result.text_content
    print(f"  Markdown length: {len(md_text)} chars")
    
    # Extract images from PDF
    print("  Extracting images...")
    images_by_page = extract_images_from_pdf(pdf_path, vol_id)
    total_images = sum(len(v) for v in images_by_page.values())
    print(f"  Extracted {total_images} images")
    
    # Parse TOC from markdown
    print("  Parsing TOC...")
    chapters = extract_toc_from_markdown(md_text)
    print(f"  Found {len(chapters)} chapters")
    
    # Build chapter data
    chapters_data = []
    chapter_nums = sorted(chapters.keys())
    
    for chap_num in chapter_nums:
        chap_info = chapters[chap_num]
        print(f"  Processing Chapter {chap_num}: {chap_info['title']}")
        
        sections_data = []
        
        for section in chap_info['sections']:
            # Extract content from markdown
            content_html = extract_section_content_md(md_text, section)
            
            # Collect any images (approximation based on page ~= position/1000)
            section_images = []
            
            section_data = {
                'id': section['id'].replace('.', '_'),
                'sectionId': section['id'],
                'title': section['title'],
                'level': section['level'],
                'pdfPath': metadata['pdfPath'],
                'contentHtml': content_html,
                'images': section_images
            }
            sections_data.append(section_data)
        
        chapters_data.append({
            'chapterNum': chap_num,
            'chapterTitle': chap_info['title'],
            'sections': sections_data
        })
    
    # Attach images to volume level
    all_images = []
    for page_images in images_by_page.values():
        all_images.extend(img['path'] for img in page_images)
    
    metadata['chapters'] = chapters_data
    metadata['images'] = all_images
    
    return metadata


def main():
    """Main processing function."""
    volumes_data = []
    
    pdf_files = sorted(RESOURCES_DIR.glob("*.pdf"))
    print(f"Found {len(pdf_files)} PDF files")
    
    for pdf_path in pdf_files:
        if pdf_path.name.startswith('.'):
            continue
        
        try:
            volume_data = process_volume(pdf_path)
            volumes_data.append(volume_data)
        except Exception as e:
            print(f"Error processing {pdf_path.name}: {e}")
            import traceback
            traceback.print_exc()
    
    # Sort by volume number
    vol_order = {'vol1': 1, 'vol2': 2, 'vol3': 3, 'vol4': 4, 'vol5': 5, 'other': 99}
    volumes_data.sort(key=lambda v: vol_order.get(v['volumeId'], 99))
    
    # Save to JSON
    output_path = OUTPUT_DIR / "cimo_guide.json"
    with open(output_path, "w") as f:
        json.dump(volumes_data, f, indent=2)
    
    print(f"\nDone! Data saved to {output_path}")
    
    for vol in volumes_data:
        total_sections = sum(len(c['sections']) for c in vol['chapters'])
        print(f"  {vol['volumeNum']}: {vol['volumeTitle'][:40]} - {len(vol['chapters'])} chapters, {total_sections} sections")


if __name__ == "__main__":
    main()
