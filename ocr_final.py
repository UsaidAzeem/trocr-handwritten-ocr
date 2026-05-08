import gradio as gr
import cv2
import numpy as np
import re
import torch
from PIL import Image
from transformers import TrOCRProcessor, VisionEncoderDecoderModel
from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
import tempfile
import os
import json
from collections import Counter

device = "cuda" if torch.cuda.is_available() else "cpu"
print(f"Using device: {device}")

# Load models
processor = TrOCRProcessor.from_pretrained("microsoft/trocr-base-handwritten")
model = VisionEncoderDecoderModel.from_pretrained("microsoft/trocr-base-handwritten").to(device)
model.eval()

# Mistral 7B (optional - skipped by default to avoid long download)
mistral_available = False
print("Mistral 7B: Disabled. Using keyword fallback detection.")

# Memory
USER_PREFERENCES_FILE = "user_prefs.json"

def load_preferences():
    if os.path.exists(USER_PREFERENCES_FILE):
        with open(USER_PREFERENCES_FILE, 'r') as f:
            return json.load(f)
    return {"last_format": None}

def save_preferences(prefs):
    with open(USER_PREFERENCES_FILE, 'w') as f:
        json.dump(prefs, f)

user_prefs = load_preferences()

# 1. Document Type Detection
DOCUMENT_KEYWORDS = {
    "resume": {"keywords": ["education","experience","skills","work","employment",
        "qualification","curriculum","vitae","cv","resume","objective","summary",
        "projects","achievements"], "weight": 1.0},
    "invoice": {"keywords": ["invoice","bill","total","amount","due","payment",
        "tax","subtotal","quantity","rate","date","number","billing","item"], "weight": 1.0},
    "notes": {"keywords": ["note","meeting","minutes","agenda","summary",
        "discussion","topic","action","todo","task"], "weight": 0.8}
}

def detect_document_type_keyword(text):
    text_lower = text.lower()
    scores = {k: 0 for k in DOCUMENT_KEYWORDS}
    for doc_type, config in DOCUMENT_KEYWORDS.items():
        for kw in config["keywords"]:
            scores[doc_type] += text_lower.count(kw) * config["weight"]
    total = sum(scores.values())
    if total > 0:
        for k in scores:
            scores[k] = round(scores[k]/total*100, 1)
    best_type = max(scores, key=scores.get)
    return best_type, scores[best_type], scores

def detect_document_type_mistral(text):
    if not mistral_available:
        return None, 0, {}
    prompt = f"<s>[INST] Classify as resume, invoice, or notes. Text: {text[:800]}\\nClass: [/INST]"
    try:
        inputs = mistral_tokenizer(prompt, return_tensors="pt").to(device)
        with torch.no_grad():
            out = mistral_model.generate(inputs["input_ids"], max_new_tokens=20, temperature=0.1)
        resp = mistral_tokenizer.decode(out[0], skip_special_tokens=True).lower()
        for t in ["resume","invoice","notes"]:
            if t in resp:
                return t, 85, {"method": "mistral"}
    except Exception as e:
        print(f"Mistral error: {e}")
    return None, 0, {}

def detect_document_type(text):
    if mistral_available:
        t, conf, det = detect_document_type_mistral(text)
        if t:
            return t, conf, det
    return detect_document_type_keyword(text)

def explain_classification(text, doc_type):
    if mistral_available:
        prompt = f"<s>[INST] Explain in 1 sentence why this is {doc_type}: {text[:500]}[/INST]"
        try:
            inputs = mistral_tokenizer(prompt, return_tensors="pt").to(device)
            with torch.no_grad():
                out = mistral_model.generate(inputs["input_ids"], max_new_tokens=30, temperature=0.1)
            return mistral_tokenizer.decode(out[0], skip_special_tokens=True).split("[/INST]")[-1].strip()
        except:
            pass
    keywords_found = [k for k in DOCUMENT_KEYWORDS.get(doc_type, {}).get("keywords", []) if k in text.lower()][:5]
    return f"Detected {doc_type} because of keywords: {', '.join(keywords_found)}"

# 2. Decision Engine
def decide_formatting_strategy(doc_type, user_override=None):
    if user_override and user_override != "Auto-detect":
        doc_type = user_override.lower()
    return {
        "resume": {"headings": True, "bold_titles": True, "spacing": 1.15, "font_size": 11,
                   "sections": ["education","experience","skills","projects"]},
        "invoice": {"headings": True, "bold_titles": True, "spacing": 1.0, "font_size": 10},
        "notes": {"headings": False, "bold_titles": False, "spacing": 1.5, "font_size": 11}
    }.get(doc_type, {"headings": False, "bold_titles": False, "spacing": 1.5, "font_size": 11})

# Helpers
def clean_text(text):
    return re.sub(r'[\x00-\x1F]', '', text)

def preprocess(img):
    gray = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2GRAY)
    gray = cv2.normalize(gray, None, 0, 255, cv2.NORM_MINMAX)
    return gray

def check_image_quality(img):
    gray = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2GRAY)
    blur = cv2.Laplacian(gray, cv2.CV_64F).var()
    return "Warning: Low quality image (blur < 50)." if blur < 50 else None

def extract_strips(img, strip_height=64, stride=32):
    h, w = img.shape
    return [img[y:y+strip_height,:] for y in range(0, h-strip_height, stride) if np.mean(img[y:y+strip_height,:]) < 240]

def detect_line_gaps(strip_positions, threshold=20):
    return [i for i in range(1, len(strip_positions)) if strip_positions[i]-strip_positions[i-1] > threshold]

def detect_bold_regions(strip):
    gray = cv2.cvtColor(strip, cv2.COLOR_BGR2GRAY) if len(strip.shape)==3 else strip
    return (cv2.Canny(gray,50,150)>0).sum()/gray.size > 0.1

def detect_alignment(img, strip):
    gray = cv2.cvtColor(strip, cv2.COLOR_BGR2GRAY) if len(strip.shape)==3 else strip
    cnts, _ = cv2.findContours(gray, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not cnts:
        return "left"
    cxs = [cv2.moments(c)["m10"]/cv2.moments(c)["m00"] for c in cnts if cv2.moments(c)["m00"]>0]
    return "center" if cxs and abs(np.mean(cxs)-img.shape[1]/2) < img.shape[1]*0.1 else "left"

def trocr_batch(strips, img, batch_size=8):
    texts, bold_flags, alignments = [], [], []
    h, w = img.shape
    strip_positions = [y for y in range(0, h-64, 32) if np.mean(img[y:y+64,:]) < 240]
    gaps = detect_line_gaps(strip_positions)
    for i in range(0, len(strips), batch_size):
        batch = strips[i:i+batch_size]
        images = [Image.fromarray(s).convert("RGB") for s in batch]
        for s in batch:
            bold_flags.append(detect_bold_regions(s))
            alignments.append(detect_alignment(img, s))
        pixel_values = processor(images, return_tensors="pt", padding=True).pixel_values.to(device)
        with torch.no_grad():
            ids = model.generate(pixel_values, max_length=128, num_beams=4)
        decoded = processor.batch_decode(ids, skip_special_tokens=True)
        texts.extend([clean_text(t) for t in decoded if len(t.strip())>2])
    formatted = []
    for i, t in enumerate(texts):
        if i in gaps:
            formatted.append("")
        formatted.append(t)
    raw_text = "\n".join(texts)
    formatted_text = "\n".join(formatted)
    return raw_text, formatted_text, bold_flags, alignments

# 3. Smart Formatting Module
def create_smart_word_doc(text, bold_flags, alignments, doc_type, strategy):
    doc = Document()
    style = doc.styles['Normal']
    style.font.name = 'Calibri'
    style.font.size = Pt(strategy.get("font_size", 11))
    paragraphs = text.split("\n")
    for i, para_text in enumerate(paragraphs):
        if not para_text.strip():
            continue
        is_header = False
        if doc_type=="resume" and strategy.get("headings") and any(s in para_text.lower() for s in strategy.get("sections",[])):
            is_header = True
        if is_header:
            p = doc.add_heading(para_text, level=2)
        else:
            p = doc.add_paragraph()
            run = p.add_run(para_text)
            if (i<len(bold_flags) and bold_flags[i]) or (strategy.get("bold_titles") and i==0):
                run.bold = True
        if i<len(alignments):
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if alignments[i]=="center" else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.line_spacing = strategy.get("spacing", 1.15)
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".docx")
    doc.save(tmp.name)
    return tmp.name

# 7. Confidence / Error Awareness
def check_ocr_confidence(text, strips):
    warnings = []
    if len(text.strip()) < 30:
        warnings.append("Low confidence: < 30 characters detected.")
    if not strips:
        warnings.append("No text regions detected.")
    words = text.split()
    if len(words)>10:
        most_common = Counter(words).most_common(1)[0]
        if most_common[1] > len(words)*0.3:
            warnings.append("Possible OCR error: High repetition.")
    return warnings

# 4. Improved Pipeline
def smart_ocr_pipeline(image, user_doc_type="Auto-detect"):
    if image is None:
        return "", "Upload image.", None, "No image.", "", ""
    warnings = []
    quality_warn = check_image_quality(image)
    if quality_warn:
        warnings.append(quality_warn)
    gray = preprocess(image)
    strips = extract_strips(gray)
    if not strips:
        return "", "No text detected.", None, "No text.", "", ""
    raw_text, formatted_text, bold_flags, alignments = trocr_batch(strips, gray)
    if not formatted_text.strip():
        return raw_text, "No text detected.", None, "Empty output.", "", ""
    warnings.extend(check_ocr_confidence(formatted_text, strips))
    if user_doc_type != "Auto-detect":
        doc_type = user_doc_type.lower()
        confidence = 100
        explanation = f"User selected: {user_doc_type}"
    else:
        doc_type, confidence, det = detect_document_type(formatted_text)
        explanation = explain_classification(formatted_text, doc_type) if doc_type else "Could not classify."
    user_prefs["last_format"] = doc_type
    save_preferences(user_prefs)
    strategy = decide_formatting_strategy(doc_type, user_doc_type)
    docx_path = create_smart_word_doc(formatted_text, bold_flags, alignments, doc_type, strategy)
    status = "Done!" + ("\n" + "\n".join(warnings) if warnings else "")
    det_info = f"Detected: {doc_type.upper()} ({confidence}%)"
    return raw_text, formatted_text, docx_path, det_info, status, explanation

# 5. Human-in-the-Loop UI
with gr.Blocks(title="Smart OCR Phase 2") as demo:
    gr.Markdown("# Smart OCR System - Phase 2")
    gr.Markdown("AI-powered document understanding with Mistral 7B")
    
    with gr.Row():
        with gr.Column():
            img_input = gr.Image(type="pil", label="Upload Document")
            doc_type_dd = gr.Dropdown(["Auto-detect","Resume","Invoice","Notes"], value="Auto-detect", label="Document Type")
            btn_extract = gr.Button("Extract Text", variant="primary")
            btn_rerun = gr.Button("Re-run OCR")
            img_preview = gr.Image(label="Preview", interactive=False)
            status_box = gr.Textbox(label="Status", value="Waiting...", interactive=False)
        
        with gr.Column():
            with gr.Tabs():
                with gr.Tab("Extracted Text"):
                    text_output = gr.Textbox(lines=15, label="Text")
                with gr.Tab("Raw Text"):
                    raw_output = gr.Textbox(lines=15, label="Raw", interactive=False)
            detection_info = gr.Textbox(label="AI Detection", interactive=False)
            explanation_box = gr.Textbox(label="Explanation", interactive=False)
            download_btn = gr.File(label="Download Word File")
    
    with gr.Row():
        gr.Markdown(f"Memory: Last format = {user_prefs.get('last_format','None')}")
    
    def process_image(image):
        return image, "Processing...", "", "", "", None
    
    def extract_text(image, doc_type):
        raw_text, formatted_text, docx_path, det, status, exp = smart_ocr_pipeline(image, doc_type)
        return formatted_text, raw_text, docx_path, det, status, exp
    
    img_input.change(process_image, [img_input], [img_preview, status_box, text_output, raw_output, detection_info, download_btn])
    btn_extract.click(extract_text, [img_input, doc_type_dd], [text_output, raw_output, download_btn, detection_info, status_box, explanation_box])
    btn_rerun.click(extract_text, [img_input, doc_type_dd], [text_output, raw_output, download_btn, detection_info, status_box, explanation_box])

demo.launch(share=True)
