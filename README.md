# Handwritten OCR using TrOCR

AI-powered handwritten text recognition using Microsoft's TrOCR model with smart document formatting.

## Features
- Handwritten OCR via **Microsoft TrOCR** (microsoft/trocr-base-handwritten)
- **Document type detection** (Resume / Invoice / Notes) via keyword scoring
- **Smart formatting** - auto-generates formatted `.docx` files per document type
- **Gradio web UI** with human-in-the-loop override
- **Confidence & error awareness** (blur detection, repetition detection)
- **Memory system** - remembers last document type preference

## Quick Start

```bash
pip install -r requirements.txt
python ocr_final.py
```

This launches a Gradio UI at `http://127.0.0.1:7860` (or a public share link).

## Usage
1. Upload a handwritten document image
2. Select document type (Auto-detect / Resume / Invoice / Notes)
3. Click **Extract Text**
4. View formatted text, raw OCR output, and AI detection
5. Download the formatted Word document

## Tech Stack
- PyTorch + Transformers (TrOCR)
- Gradio (Web UI)
- OpenCV (Image Processing)
- python-docx (Word Generation)

## Demo Image
Use `2ae234b0-7e9d-4df4-bbe7-9523cd7e00e3.jpeg` as a sample input.
