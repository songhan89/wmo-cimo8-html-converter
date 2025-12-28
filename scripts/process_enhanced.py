#!/usr/bin/env python3
"""
Enhanced PDF to HTML conversion for WMO CIMO Guide 8.
Uses pdfplumber to extract text with formatting, inline images, and equations.
"""

import os
import json
import re
import html
from pathlib import Path
from collections import defaultdict
from io import BytesIO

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

# Font patterns for detecting bold/italic
BOLD_PATTERNS = ['bold', 'Bold', 'BOLD', '-B', 'Bd']
ITALIC_PATTERNS = ['italic', 'Italic', 'ITALIC', '-I', 'It', 'Oblique']
MATH_FONT_PATTERNS = ['CMMI', 'CMSY', 'Symbol', 'Math', 'MT Extra', 'Cambria Math']

def is_bold(fontname):
    """Check if font is bold based on fontname."""
    if not fontname:
        return False
    return any(p in fontname for p in BOLD_PATTERNS)

def is_italic(fontname):
    """Check if font is italic based on fontname."""
    if not fontname:
        return False
    return any(p in fontname for p in ITALIC_PATTERNS)

def is_math_font(fontname):
    """Check if font is a math/equation font."""
    if not fontname:
        return False
    return any(p in fontname for p in MATH_FONT_PATTERNS)


def extract_images_from_page(page, page_num, output_dir, section_id):
    """Extract images from a PDF page and return their info with positions."""
    images_info = []
    
    try:
        for img_idx, img in enumerate(page.images):
            # Get image bounding box
            x0, top, x1, bottom = img['x0'], img['top'], img['x1'], img['bottom']
            
            # Try to extract the image
            try:
                # Get the image object
                image_bbox = (x0, top, x1, bottom)
                cropped = page.within_bbox(image_bbox)
                
                # Alternative: use page.to_image() and crop
                page_img = page.to_image(resolution=150)
                
                # Calculate crop coordinates (page coordinates to image pixels)
                scale = 150 / 72  # PDF points to pixels at 150 DPI
                crop_box = (
                    int(x0 * scale),
                    int(top * scale),
                    int(x1 * scale),
                    int(bottom * scale)
                )
                
                # Save image
                img_filename = f"p{page_num:03d}_img{img_idx:03d}.png"
                img_path = output_dir / img_filename
                
                # Get the PIL image and crop
                pil_img = page_img.original
                if crop_box[2] > crop_box[0] and crop_box[3] > crop_box[1]:
                    cropped_img = pil_img.crop(crop_box)
                    # Only save if image is meaningful size
                    if cropped_img.width > 30 and cropped_img.height > 30:
                        cropped_img.save(str(img_path), 'PNG')
                        
                        images_info.append({
                            'filename': img_filename,
                            'page': page_num,
                            'top': top,  # Y position for ordering
                            'path': f"/assets/images/{section_id}/{img_filename}"
                        })
            except Exception as e:
                print(f"  Warning: Could not extract image {img_idx} on page {page_num}: {e}")
                continue
                
    except Exception as e:
        print(f"  Warning: Error processing images on page {page_num}: {e}")
    
    return images_info


def detect_equation_regions(page, chars):
    """
    Detect equation regions in the page based on:
    1. Lines ending with equation numbers like (2.1), (2.2)
    2. Lines containing math font characters
    3. Lines with symbols like =, Greek letters that look like equations
    
    Returns list of bounding boxes (x0, top, x1, bottom) for equation regions.
    """
    if not chars:
        return []
    
    # Group chars by line (Y position)
    lines = defaultdict(list)
    for char in chars:
        line_y = round(char['top'] / 5) * 5  # Group within 5 points
        lines[line_y].append(char)
    
    equation_regions = []
    equation_number_pattern = re.compile(r'\(\d+\.\d+[a-z]?\)$')
    
    for line_y in sorted(lines.keys()):
        line_chars = sorted(lines[line_y], key=lambda c: c['x0'])
        if not line_chars:
            continue
            
        # Get line text
        line_text = ''.join(c.get('text', '') for c in line_chars).strip()
        
        # Check if line ends with equation number like (2.1)
        has_eq_number = equation_number_pattern.search(line_text)
        
        # Check for math fonts
        has_math_font = any(is_math_font(c.get('fontname', '')) for c in line_chars)
        
        # Check for equation-like patterns (contains = and is short)
        has_equation_pattern = (
            '=' in line_text and 
            len(line_text) < 150 and 
            not line_text.startswith('where') and
            not line_text.startswith('Where')
        )
        
        # If this looks like an equation line, get its bounding box
        if has_eq_number or has_math_font or (has_equation_pattern and len(line_text) < 80):
            x0 = min(c['x0'] for c in line_chars)
            x1 = max(c['x1'] for c in line_chars)
            top = min(c['top'] for c in line_chars)
            bottom = max(c['bottom'] for c in line_chars)
            
            # Expand region slightly to capture full equation
            equation_regions.append({
                'bbox': (max(0, x0 - 10), max(0, top - 5), x1 + 10, bottom + 5),
                'top': top,
                'text': line_text
            })
    
    return equation_regions


def extract_equation_images(page, page_num, output_dir, section_id, equation_regions):
    """Extract detected equation regions as images."""
    equation_images = []
    
    if not equation_regions:
        return equation_images
    
    try:
        page_img = page.to_image(resolution=200)  # Higher resolution for equations
        pil_img = page_img.original
        scale = 200 / 72
        
        for eq_idx, eq_region in enumerate(equation_regions):
            x0, top, x1, bottom = eq_region['bbox']
            
            crop_box = (
                int(x0 * scale),
                int(top * scale),
                int(x1 * scale),
                int(bottom * scale)
            )
            
            if crop_box[2] > crop_box[0] and crop_box[3] > crop_box[1]:
                cropped_img = pil_img.crop(crop_box)
                
                # Only save if meaningful size
                if cropped_img.width > 50 and cropped_img.height > 10:
                    eq_filename = f"p{page_num:03d}_eq{eq_idx:03d}.png"
                    eq_path = output_dir / eq_filename
                    
                    # Add white background if needed
                    if cropped_img.mode == 'RGBA':
                        bg = Image.new('RGB', cropped_img.size, (255, 255, 255))
                        bg.paste(cropped_img, mask=cropped_img.split()[3])
                        cropped_img = bg
                    
                    cropped_img.save(str(eq_path), 'PNG')
                    
                    equation_images.append({
                        'filename': eq_filename,
                        'page': page_num,
                        'top': eq_region['top'],
                        'path': f"/assets/images/{section_id}/{eq_filename}",
                        'text': eq_region['text']  # Original text for caption
                    })
    except Exception as e:
        print(f"  Warning: Could not extract equations on page {page_num}: {e}")
    
    return equation_images


def chars_to_html(chars, page_height):
    """Convert a list of character objects to HTML with formatting."""
    if not chars:
        return ""
    
    # Group chars into lines based on Y position (top)
    lines = defaultdict(list)
    for char in chars:
        # Round Y to group chars on same line (within 3 points)
        line_y = round(char['top'] / 3) * 3
        lines[line_y].append(char)
    
    html_parts = []
    current_paragraph = []
    last_y = None
    
    for line_y in sorted(lines.keys()):
        line_chars = sorted(lines[line_y], key=lambda c: c['x0'])
        
        # Check for large gap indicating new paragraph
        if last_y is not None and (line_y - last_y) > 20:
            if current_paragraph:
                html_parts.append('<p>' + ''.join(current_paragraph) + '</p>')
                current_paragraph = []
        
        last_y = line_y
        
        # Process chars in line with formatting
        line_html = process_line_chars(line_chars)
        current_paragraph.append(line_html + ' ')
    
    # Flush remaining paragraph
    if current_paragraph:
        html_parts.append('<p>' + ''.join(current_paragraph) + '</p>')
    
    return '\n'.join(html_parts)


def process_line_chars(chars):
    """Process characters in a line, applying bold/italic formatting."""
    if not chars:
        return ""
    
    result = []
    current_text = []
    current_bold = False
    current_italic = False
    
    for char in chars:
        text = char.get('text', '')
        if not text:
            continue
            
        fontname = char.get('fontname', '')
        char_bold = is_bold(fontname)
        char_italic = is_italic(fontname)
        
        # Check if formatting changed
        if char_bold != current_bold or char_italic != current_italic:
            # Flush current text with previous formatting
            if current_text:
                formatted = format_text(''.join(current_text), current_bold, current_italic)
                result.append(formatted)
                current_text = []
            
            current_bold = char_bold
            current_italic = char_italic
        
        current_text.append(html.escape(text))
    
    # Flush remaining text
    if current_text:
        formatted = format_text(''.join(current_text), current_bold, current_italic)
        result.append(formatted)
    
    return ''.join(result)


def format_text(text, bold, italic):
    """Wrap text with HTML tags based on formatting."""
    if not text.strip():
        return text
    
    if bold and italic:
        return f'<strong><em>{text}</em></strong>'
    elif bold:
        return f'<strong>{text}</strong>'
    elif italic:
        return f'<em>{text}</em>'
    return text


def detect_heading(line_text, chars):
    """Detect if a line is a heading based on text patterns and font size."""
    text = line_text.strip()
    
    # Chapter heading pattern
    if re.match(r'^CHAPTER\s+\d+\.', text, re.IGNORECASE):
        return 'h1'
    
    # Annex heading
    if re.match(r'^ANNEX\s+\d+[A-Z]?\.', text, re.IGNORECASE):
        return 'h1'
    
    # Section number pattern: 1.1.1 Title
    if re.match(r'^\d+(\.\d+){0,3}\s+[A-Z]', text):
        dots = text.split()[0].count('.')
        if dots == 0:
            return 'h2'
        elif dots == 1:
            return 'h3'
        else:
            return 'h4'
    
    # All caps short text (likely heading)
    if text.isupper() and len(text) > 3 and len(text) < 100:
        return 'h3'
    
    return None


def process_pdf_enhanced(pdf_path, volume_id, section_id):
    """Process a PDF with enhanced extraction."""
    print(f"Processing {pdf_path.name}...")
    
    # Create output directory for images
    img_output_dir = IMAGES_OUTPUT_DIR / volume_id / section_id
    img_output_dir.mkdir(parents=True, exist_ok=True)
    
    html_content = []
    all_images = []
    all_equations = []
    
    try:
        with pdfplumber.open(pdf_path) as pdf:
            for page_num, page in enumerate(pdf.pages, 1):
                # Extract images from this page
                page_images = extract_images_from_page(page, page_num, img_output_dir, f"{volume_id}/{section_id}")
                all_images.extend(page_images)
                
                # Extract text with character info
                chars = page.chars
                
                if not chars:
                    continue
                
                # Detect equation regions BEFORE converting to HTML
                equation_regions = detect_equation_regions(page, chars)
                
                # Extract equations as images
                equation_images = extract_equation_images(page, page_num, img_output_dir, f"{volume_id}/{section_id}", equation_regions)
                all_equations.extend(equation_images)
                
                # Get y-positions of equation regions to filter from text
                equation_y_ranges = []
                for eq in equation_regions:
                    bbox = eq['bbox']
                    equation_y_ranges.append((bbox[1], bbox[3]))  # top, bottom
                
                # Filter out chars that are in equation regions (we'll show them as images)
                filtered_chars = []
                for char in chars:
                    char_y = char['top']
                    in_equation = False
                    for eq_top, eq_bottom in equation_y_ranges:
                        if eq_top <= char_y <= eq_bottom:
                            in_equation = True
                            break
                    if not in_equation:
                        filtered_chars.append(char)
                
                # Convert remaining chars to HTML
                page_html = chars_to_html(filtered_chars, page.height)
                
                # Insert equation images where they belong
                for eq_img in equation_images:
                    page_html += f'\n<figure class="equation-figure"><img src="{eq_img["path"]}" alt="Equation" class="equation-image" loading="lazy" /></figure>\n'
                
                # Insert regular images
                for img_info in page_images:
                    page_html += f'\n<figure class="inline-figure"><img src="{img_info["path"]}" alt="Figure" loading="lazy" /><figcaption>Figure (Page {page_num})</figcaption></figure>\n'
                
                html_content.append(page_html)
                
    except Exception as e:
        print(f"Error processing {pdf_path}: {e}")
        import traceback
        traceback.print_exc()
        return {"contentHtml": f"<p>Error processing PDF: {e}</p>", "images": []}
    
    full_html = '\n'.join(html_content)
    
    # Post-process to detect headings
    full_html = post_process_headings(full_html)
    
    return {
        "contentHtml": full_html,
        "images": [img['path'] for img in all_images] + [eq['path'] for eq in all_equations]
    }


def post_process_headings(html_content):
    """Post-process HTML to convert detected headings."""
    # Pattern for section headings in paragraphs
    patterns = [
        (r'<p>\s*(CHAPTER\s+\d+\.\s*[^<]+)</p>', r'<h1>\1</h1>'),
        (r'<p>\s*(ANNEX\s+\d+[A-Z]?\.\s*[^<]+)</p>', r'<h1>\1</h1>'),
        (r'<p>\s*(\d+\s+[A-Z][^<]{5,80})</p>', r'<h2>\1</h2>'),  # 1  Title
        (r'<p>\s*(\d+\.\d+\s+[A-Z][^<]{5,80})</p>', r'<h3>\1</h3>'),  # 1.1 Title
        (r'<p>\s*(\d+\.\d+\.\d+\s+[A-Z][^<]{5,80})</p>', r'<h4>\1</h4>'),  # 1.1.1 Title
    ]
    
    for pattern, replacement in patterns:
        html_content = re.sub(pattern, replacement, html_content)
    
    return html_content


def parse_filename(filename):
    """Parse filename to extract order, section ID, and title."""
    stem = Path(filename).stem
    
    match = re.match(r'^(\d+)_(\d+)?-?(.+)$', stem)
    if not match:
        return (999, stem, stem.replace('-', ' ').replace('_', ' '))
    
    order = int(match.group(1))
    section_part = match.group(2)
    title_part = match.group(3)
    
    clean_title = title_part.replace('-', ' ').strip()
    if clean_title:
        clean_title = clean_title[0].upper() + clean_title[1:]
    
    if section_part:
        chapter_num = int(section_part[0]) if len(section_part) >= 1 else order
        section_num = int(section_part[1:]) if len(section_part) > 1 else 0
        if section_num > 0:
            section_id = f"{chapter_num}.{section_num}"
        else:
            section_id = f"{chapter_num}"
    else:
        section_id = clean_title.split()[0] if clean_title else "Other"
    
    return (order, section_id, clean_title)


def extract_volume_info(folder_name):
    """Extract volume title and version from folder name."""
    # Extract year/version
    version_match = re.search(r'(\d{4})', folder_name)
    version = version_match.group(1) if version_match else "Unknown"
    
    # Extract title
    title_match = re.search(r'Volume\s+[IVX]+\s*[–-]\s*(.+)$', folder_name)
    title = title_match.group(1).strip() if title_match else folder_name
    
    return title, version


def copy_pdf(src_path, volume_id):
    """Copy PDF to public folder for download links."""
    dest_dir = PDFS_OUTPUT_DIR / volume_id
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_path = dest_dir / src_path.name
    
    import shutil
    shutil.copy2(src_path, dest_path)
    
    return f"/pdfs/{volume_id}/{src_path.name}"


def main():
    volumes_data = []
    
    volume_dirs = sorted([d for d in RESOURCES_DIR.iterdir() if d.is_dir() and not d.name.startswith('.')])
    
    for vol_dir in volume_dirs:
        vol_name = vol_dir.name
        
        # Determine Volume ID - check longer matches first!
        if "Volume III" in vol_name:
            vol_id, vol_num = "vol3", "III"
        elif "Volume II" in vol_name:
            vol_id, vol_num = "vol2", "II"
        elif "Volume I " in vol_name or "Volume I–" in vol_name:
            vol_id, vol_num = "vol1", "I"
        elif "Volume IV" in vol_name:
            vol_id, vol_num = "vol4", "IV"
        elif "Volume V" in vol_name:
            vol_id, vol_num = "vol5", "V"
        else:
            vol_id, vol_num = "other", "?"
        
        vol_title, vol_version = extract_volume_info(vol_name)
        print(f"\nProcessing Volume {vol_num}: {vol_title} (v{vol_version})")
        
        # Group sections by chapter
        chapters_dict = defaultdict(list)
        pdf_files = list(vol_dir.glob("*.pdf"))
        
        for pdf_file in pdf_files:
            order, section_id_parsed, clean_title = parse_filename(pdf_file.name)
            
            # Determine chapter number
            if section_id_parsed and section_id_parsed[0].isdigit():
                chapter_num = int(section_id_parsed.split('.')[0])
            else:
                chapter_num = 999  # Annexes at end
            
            section_file_id = pdf_file.stem.split('-')[0]
            
            # Copy PDF for download
            pdf_link = copy_pdf(pdf_file, vol_id)
            
            # Process with enhanced extraction
            result = process_pdf_enhanced(pdf_file, vol_id, section_file_id)
            
            section_data = {
                "id": section_file_id,
                "sectionId": section_id_parsed,
                "title": clean_title,
                "order": order,
                "pdfPath": pdf_link,
                "contentHtml": result["contentHtml"],
                "images": result["images"]
            }
            
            chapters_dict[chapter_num].append(section_data)
        
        # Build chapters array
        chapters = []
        for chapter_num in sorted(chapters_dict.keys()):
            sections = sorted(chapters_dict[chapter_num], key=lambda x: x["order"])
            
            chapter_title = f"Chapter {chapter_num}" if chapter_num < 999 else "Annexes & References"
            
            chapters.append({
                "chapterNum": chapter_num,
                "chapterTitle": chapter_title,
                "sections": sections
            })
        
        volumes_data.append({
            "volumeId": vol_id,
            "volumeNum": vol_num,
            "volumeTitle": vol_title,
            "version": vol_version,
            "chapters": chapters
        })
    
    # Save to JSON
    output_path = OUTPUT_DIR / "cimo_guide.json"
    with open(output_path, "w") as f:
        json.dump(volumes_data, f, indent=2)
    
    print(f"\nDone! Data saved to {output_path}")


if __name__ == "__main__":
    main()
