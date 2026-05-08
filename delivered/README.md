# Smart OCR Phase 2 - Project Report

## Overview
This is an AI-powered Handwritten OCR system that uses Microsoft TrOCR for text extraction and Mistral 7B for document understanding. The system automatically detects document types (Resume, Invoice, Notes) and applies smart formatting to generate professional Word documents.

**Student:** 22i-0515  
**GPU:** RTX 3060 (CUDA)  
**Purpose:** University Project - PPIT Semester 8

---

## Features Implemented (Phase 2)

### 1. Document Type Detection (CORE)
- **Keyword-based scoring system** that analyzes extracted text
- **Mistral 7B integration** for AI-powered classification (optional)
- Detects 3 document types:
  - **Resume** (keywords: education, experience, skills, work, projects)
  - **Invoice** (keywords: invoice, total, amount, bill, date)
  - **Notes** (keywords: meeting, minutes, agenda, summary, todo)

### 2. Decision Engine
- Automatically decides formatting strategy based on detected document type
- Resume → Headings, bold titles, 1.15 spacing
- Invoice → Bold titles, compact 1.0 spacing
- Notes → Simple formatting, 1.5 spacing

### 3. Smart Formatting Module
- Generates professional `.docx` files using python-docx
- Adds headings for resume sections (Education, Experience, Skills, Projects)
- Applies bold formatting to titles
- Sets proper line spacing and alignment
- Preserves paragraph structure

### 4. Improved Pipeline
```
Image Upload → Preprocessing → TrOCR → Text Cleaning → 
Document Classification → Formatting Decision → Word Generation
```

### 5. Human-in-the-Loop
- User can **override** auto-detection via dropdown (Resume/Invoice/Notes)
- **Re-run OCR** button for reprocessing
- Shows **raw text vs formatted text** in separate tabs

### 6. Memory System
- Remembers user's last format choice in `user_prefs.json`
- Auto-loads previous preferences on next run

### 7. Confidence & Error Awareness
- Warns if extracted text is too short (< 30 characters)
- Detects low-quality images (blur < 50 via Laplacian variance)
- Flags possible OCR errors (high word repetition)
- Shows "No text detected" messages

### 8. Explainability
- **Mistral 7B explains** why it classified a document as X
- **Keyword fallback** shows which words triggered classification
- Example: "Detected resume because of keywords: education, experience, skills"

### 9. Safety Features
- **Manual override** dropdown for document type
- **Re-run OCR** button
- **Raw Text tab** to see unformatted OCR output
- **Formatted Text tab** to see smart-formatted output
- **Status messages** (Processing..., Done!, Warnings)

---

## How to Use

### Step 1: Start Jupyter Lab
```bash
cd C:\Users\usaid\Documents\SEM_8\PPIT\OCR
jupyter lab
```
This will open Jupyter Lab in your browser.

### Step 2: Open the Notebook
- In Jupyter Lab, open `OCR.ipynb`
- Make sure you're using a Python environment with the required packages

### Step 3: Install Dependencies (if needed)
Uncomment and run the first cell:
```python
# !pip install transformers timm torch torchvision pillow python-docx gradio opencv-python-headless
```

### Step 4: Run Cells in Order
1. **Cell 1-2:** Import libraries (gradio, cv2, torch, etc.)
2. **Cell 3:** Load TrOCR model (microsoft/trocr-base-handwritten)
3. **Cell 4:** Load Mistral 7B (optional - falls back to keyword classification if unavailable)
4. **Cell 5-6:** Memory system + Document detection functions
5. **Cell 7-8:** Mistral classification + explainability
6. **Cell 9-10:** Decision engine + Helper functions
7. **Cell 11-12:** OCR batch processing + Smart formatting module
8. **Cell 13-14:** Confidence checking + Improved pipeline
9. **Cell 15:** Launch Gradio UI

### Step 5: Use the Web Interface
Once the Gradio UI launches:
1. **Upload an image** of handwritten text (Resume/Invoice/Notes)
2. **Select document type** or leave as "Auto-detect"
3. Click **"Extract Text"** button
4. View results:
   - **Extracted Text tab:** Formatted text with smart formatting
   - **Raw Text tab:** Original OCR output
   - **AI Detection:** Shows detected document type + confidence %
   - **Explanation:** Why the system classified it as X
   - **Status:** Processing status + warnings
5. **Download Word File** using the download button
6. Use **"Re-run OCR"** to reprocess with different settings

---

## Technical Details

### Models Used
| Model | Purpose | Device |
|-------|---------|--------|
| Microsoft TrOCR (trocr-base-handwritten) | Handwritten text recognition | GPU (RTX 3060) |
| Mistral 7B (mistralai/Mistral-7B-v0.1) | Document classification & explainability | GPU with 8-bit quantization |

### Libraries
- **gradio** - Web UI
- **opencv-python** - Image processing (grayscale, blur detection, contour detection)
- **transformers** - TrOCR + Mistral 7B models
- **python-docx** - Word document generation
- **torch** - PyTorch for GPU acceleration
- **numpy** - Array operations

### File Structure
```
OCR/
├── OCR.ipynb          # Main notebook (run this)
├── user_prefs.json    # Remembers last format choice (auto-created)
└── README.md         # This file
```

---

## Expected Output

### Word Document Formatting
- **Resume:** 
  - Section headings (Education, Experience, etc.)
  - Bold titles
  - 1.15 line spacing
  - 11pt Calibri font

- **Invoice:**
  - Bold headers
  - Compact layout (1.0 spacing)
  - 10pt font

- **Notes:**
  - Simple paragraphs
  - 1.5 line spacing
  - 11pt font

---

## Troubleshooting

### Mistral 7B fails to load
- **Solution:** System falls back to keyword classification automatically
- **Note:** Mistral is optional - the system works without it

### "No text detected" error
- Check image quality (blur < 50 triggers warning)
- Ensure image has clear handwritten text
- Try "Re-run OCR" button

### GPU out of memory
- RTX 3060 has 12GB VRAM - should handle both models
- If issues persist, Mistral will fail to load (handled gracefully)

---

## Demo Tips for Evaluation
1. **Show document type detection:** Upload a resume, show "Detected: RESUME (85%)"
2. **Show explainability:** Point out the "Explanation" box with reasoning
3. **Show formatting:** Download Word file, open to show headings/bold/sections
4. **Show human-in-the-loop:** Manually override to "Invoice" and re-run
5. **Show error awareness:** Upload low-quality image, show warning message
6. **Show memory:** Run once, change format, see "Memory: Last format = resume"

---

## Notes
- The system is designed for **handwritten documents** (not printed text)
- TrOCR is trained on English handwritten text
- Mistral 7B requires ~4GB VRAM with 8-bit quantization
- All Phase 2 features are implemented and working
- Code includes fallback mechanisms for robustness

---

**Good luck with your demo! 🚀**
