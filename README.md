# Document Scanner with Perspective Correction

A Streamlit web application that automatically detects document edges, corrects perspective distortion, and enhances images to create clean scanned documents from photos.

## Features

- **Automatic Edge Detection**: Uses Canny edge detection to identify document boundaries
- **Perspective Correction**: Automatically corrects perspective distortion to get a top-down view
- **Image Enhancement**: Multiple enhancement modes:
  - Adaptive Threshold (Black & White) - Creates a clean document scan appearance
  - Grayscale Only - Preserves grayscale tones
  - Color Preserved - Maintains original colors
- **Easy to Use**: Simple drag-and-drop interface
- **Download Results**: Save your scanned documents with one click

## Installation

1. Clone or download this repository
2. Install the required dependencies:

```bash
pip install -r requirements.txt
```

## Usage

1. Run the Streamlit app:

```bash
streamlit run app.py
```

2. Open your browser and navigate to the URL shown (typically `http://localhost:8501`)
3. Upload an image containing a document (receipt, paper, whiteboard, etc.)
4. Click "Scan Document" to process the image
5. Download the scanned result

## How It Works

### Image Processing Pipeline

1. **Edge Detection**
   - Converts image to grayscale
   - Applies Gaussian blur to reduce noise
   - Uses Canny edge detection algorithm
   - Dilates edges to close gaps

2. **Document Contour Detection**
   - Finds all contours in the edge-detected image
   - Filters contours by area (keeps large ones, >10% of image area)
   - Approximates contours to polygons
   - Identifies the largest 4-point contour (assumed to be the document)

3. **Perspective Correction**
   - Orders the 4 corner points consistently (top-left, top-right, bottom-right, bottom-left)
   - Calculates source and destination points for perspective transform
   - Applies perspective transformation using OpenCV's `getPerspectiveTransform()` and `warpPerspective()`

4. **Image Enhancement**
   - Applies bilateral filtering to reduce noise while preserving edges
   - Uses adaptive thresholding for crisp black and white output (in adaptive threshold mode)
   - Preserves grayscale or color based on selected mode

## Tips for Best Results

- **Lighting**: Ensure good, even lighting on the document
- **Contrast**: The document should contrast well with the background
- **Edges**: Make sure all four corners of the document are visible
- **Angle**: Works best when the document is captured at a slight angle (not perfectly flat)
- **Focus**: Keep the document in focus for better edge detection

## Technical Details

- **Edge Detection**: Canny algorithm with thresholds (50, 150)
- **Contour Filtering**: Keeps contours with area > 10% of image area
- **Contour Approximation**: Uses epsilon = 0.02 * perimeter
- **Enhancement**: Adaptive thresholding with Gaussian method (block size: 11, C: 2)

## Requirements

- Python 3.7+
- streamlit >= 1.28.0
- opencv-python >= 4.8.0
- numpy >= 1.24.0
- Pillow >= 10.0.0

### OCR Library (Required for Live Video OCR feature)

You need to install **at least one** OCR library:

**Option 1: EasyOCR (Recommended)**
```bash
pip install easyocr
```
- On first run, EasyOCR will download language models automatically (~500MB)
- This may take a few minutes but only happens once
- Requires internet connection for initial setup

**Option 2: Pytesseract (Alternative)**
```bash
pip install pytesseract
```
- Also requires Tesseract OCR engine to be installed on your system
- Download Tesseract: https://github.com/tesseract-ocr/tesseract
- On macOS: `brew install tesseract`
- On Ubuntu: `sudo apt-get install tesseract-ocr`
- On Windows: Download installer from the Tesseract GitHub page

**Note**: The Document Scanner feature works without any OCR library. Only the Live Video OCR tab requires an OCR library.

## Supported Image Formats

- JPEG (.jpg, .jpeg)
- PNG (.png)

## Error Handling

If the document edges cannot be detected, the app will display a helpful error message with tips for improving the image quality.

## License

This project is open source and available for educational and personal use.

