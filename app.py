import streamlit as st
import cv2
import numpy as np
from PIL import Image
import io

# Try to import OCR libraries (optional)
try:
    import easyocr
    EASYOCR_AVAILABLE = True
except ImportError:
    EASYOCR_AVAILABLE = False

try:
    import pytesseract
    PYTESSERACT_AVAILABLE = True
except ImportError:
    PYTESSERACT_AVAILABLE = False

def order_points(pts):
    """
    Order 4 corner points in consistent order: top-left, top-right, bottom-right, bottom-left
    """
    # Initialize a list of coordinates that will be ordered
    rect = np.zeros((4, 2), dtype="float32")
    
    # The top-left point will have the smallest sum, whereas
    # the bottom-right point will have the largest sum
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]
    rect[2] = pts[np.argmax(s)]
    
    # Now, compute the difference between the points, the
    # top-right point will have the smallest difference,
    # whereas the bottom-left will have the largest difference
    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)]
    rect[3] = pts[np.argmax(diff)]
    
    return rect

def find_document_contour(image):
    """
    Detect and return the 4-point contour of the document
    """
    # Convert to grayscale
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    
    # Apply Gaussian blur to reduce noise
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    
    # Edge detection using Canny
    edged = cv2.Canny(blurred, 50, 150)
    
    # Dilate edges to close gaps
    kernel = np.ones((5, 5), np.uint8)
    dilated = cv2.dilate(edged, kernel, iterations=1)
    
    # Find contours
    contours, _ = cv2.findContours(dilated.copy(), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    if not contours:
        return None
    
    # Sort contours by area in descending order
    contours = sorted(contours, key=cv2.contourArea, reverse=True)
    
    # Loop over the contours
    for contour in contours:
        # Approximate the contour
        peri = cv2.arcLength(contour, True)
        approx = cv2.approxPolyDP(contour, 0.02 * peri, True)
        
        # If our approximated contour has four points, then we can assume we have found the document
        if len(approx) == 4:
            # Check if the contour area is significant (at least 10% of image area)
            area = cv2.contourArea(contour)
            image_area = image.shape[0] * image.shape[1]
            if area > 0.1 * image_area:
                return approx.reshape(4, 2)
    
    return None

def perspective_transform(image, pts):
    """
    Apply perspective correction to get a top-down view
    """
    # Obtain a consistent order of the points
    rect = order_points(pts)
    (tl, tr, br, bl) = rect
    
    # Compute the width of the new image
    widthA = np.sqrt(((br[0] - bl[0]) ** 2) + ((br[1] - bl[1]) ** 2))
    widthB = np.sqrt(((tr[0] - tl[0]) ** 2) + ((tr[1] - tl[1]) ** 2))
    maxWidth = max(int(widthA), int(widthB))
    
    # Compute the height of the new image
    heightA = np.sqrt(((tr[0] - br[0]) ** 2) + ((tr[1] - br[1]) ** 2))
    heightB = np.sqrt(((tl[0] - bl[0]) ** 2) + ((tl[1] - bl[1]) ** 2))
    maxHeight = max(int(heightA), int(heightB))
    
    # Construct destination points
    dst = np.array([
        [0, 0],
        [maxWidth - 1, 0],
        [maxWidth - 1, maxHeight - 1],
        [0, maxHeight - 1]
    ], dtype="float32")
    
    # Compute the perspective transform matrix and apply it
    M = cv2.getPerspectiveTransform(rect, dst)
    warped = cv2.warpPerspective(image, M, (maxWidth, maxHeight))
    
    return warped

def enhance_image(image, mode="adaptive_threshold"):
    """
    Apply contrast enhancement and adaptive thresholding for clean scan appearance
    """
    # Convert to grayscale if not already
    if len(image.shape) == 3:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        gray = image.copy()
    
    if mode == "adaptive_threshold":
        # Apply bilateral filter to reduce noise while keeping edges sharp
        denoised = cv2.bilateralFilter(gray, 9, 75, 75)
        
        # Apply adaptive thresholding for better text clarity
        # This creates a black and white document-like appearance
        thresh = cv2.adaptiveThreshold(
            denoised, 
            255, 
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
            cv2.THRESH_BINARY, 
            11, 
            2
        )
        return thresh
    elif mode == "grayscale":
        # Return grayscale only
        return gray
    else:  # color_preserved
        # Return original color image
        return image

def scan_document(image, enhancement_mode="adaptive_threshold"):
    """
    Main pipeline function that combines all steps
    """
    # Convert PIL Image to OpenCV format
    if isinstance(image, Image.Image):
        image = np.array(image)
        # Convert RGB to BGR for OpenCV
        if len(image.shape) == 3:
            image = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
    
    # Find document contour
    contour = find_document_contour(image)
    
    if contour is None:
        return None, "Could not detect document edges. Please ensure the document is clearly visible with good contrast."
    
    # Apply perspective transform
    warped = perspective_transform(image, contour)
    
    # Map enhancement mode
    mode_map = {
        "Adaptive Threshold (Black & White)": "adaptive_threshold",
        "Grayscale Only": "grayscale",
        "Color Preserved": "color_preserved"
    }
    mode = mode_map.get(enhancement_mode, "adaptive_threshold")
    
    # Enhance the image
    enhanced = enhance_image(warped, mode)
    
    return enhanced, None

@st.cache_resource
def load_ocr_reader():
    """Load EasyOCR reader (cached to avoid reloading)"""
    if not EASYOCR_AVAILABLE:
        return None
    return easyocr.Reader(['en'], gpu=False)

def preprocess_image_for_ocr(image):
    """
    Preprocess image to improve OCR accuracy
    """
    # Convert to grayscale if needed
    if len(image.shape) == 3:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        gray = image.copy()
    
    # Apply denoising
    denoised = cv2.fastNlMeansDenoising(gray, None, 10, 7, 21)
    
    # Enhance contrast using CLAHE
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(denoised)
    
    return enhanced

def extract_text_with_easyocr(image, reader, min_confidence=0.3):
    """
    Extract text from image using EasyOCR
    """
    # Preprocess image
    processed = preprocess_image_for_ocr(image)
    
    # Convert back to BGR for EasyOCR (it expects BGR format)
    if len(processed.shape) == 2:
        processed_bgr = cv2.cvtColor(processed, cv2.COLOR_GRAY2BGR)
    else:
        processed_bgr = processed
    
    # Perform OCR
    results = reader.readtext(processed_bgr)
    
    # Extract text and bounding boxes
    extracted_text = []
    annotated_image = image.copy() if len(image.shape) == 3 else cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    
    for (bbox, text, confidence) in results:
        if confidence >= min_confidence:  # Filter by minimum confidence
            extracted_text.append({
                'text': text,
                'confidence': confidence,
                'bbox': bbox
            })
            
            # Draw bounding box on image
            top_left = tuple(map(int, bbox[0]))
            bottom_right = tuple(map(int, bbox[2]))
            cv2.rectangle(annotated_image, top_left, bottom_right, (0, 255, 0), 2)
            cv2.putText(annotated_image, text, (top_left[0], top_left[1] - 10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
    
    # Combine all text
    full_text = '\n'.join([item['text'] for item in extracted_text])
    
    return full_text, extracted_text, annotated_image

def extract_text_with_pytesseract(image):
    """
    Extract text from image using pytesseract (fallback)
    """
    # Preprocess image
    processed = preprocess_image_for_ocr(image)
    
    # Convert to PIL Image for pytesseract
    pil_image = Image.fromarray(processed)
    
    # Get detailed OCR data with bounding boxes
    try:
        ocr_data = pytesseract.image_to_data(pil_image, output_type=pytesseract.Output.DICT)
    except Exception as e:
        # Fallback to simple text extraction
        full_text = pytesseract.image_to_string(pil_image)
        return full_text, [], image
    
    # Extract text and bounding boxes
    extracted_text = []
    annotated_image = image.copy() if len(image.shape) == 3 else cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    
    n_boxes = len(ocr_data['text'])
    for i in range(n_boxes):
        text = ocr_data['text'][i].strip()
        conf = int(ocr_data['conf'][i])
        
        if text and conf > 0:
            x, y, w, h = ocr_data['left'][i], ocr_data['top'][i], ocr_data['width'][i], ocr_data['height'][i]
            
            extracted_text.append({
                'text': text,
                'confidence': conf / 100.0,  # Convert to 0-1 scale
                'bbox': [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
            })
            
            # Draw bounding box
            cv2.rectangle(annotated_image, (x, y), (x + w, y + h), (0, 255, 0), 2)
            cv2.putText(annotated_image, text, (x, y - 10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
    
    # Combine all text
    full_text = '\n'.join([item['text'] for item in extracted_text])
    
    return full_text, extracted_text, annotated_image

def extract_text_from_image(image, reader=None, min_confidence=0.3, use_pytesseract=False):
    """
    Extract text from image using available OCR method
    """
    if use_pytesseract and PYTESSERACT_AVAILABLE:
        return extract_text_with_pytesseract(image)
    elif EASYOCR_AVAILABLE and reader is not None:
        return extract_text_with_easyocr(image, reader, min_confidence)
    else:
        raise ImportError("No OCR library available. Please install easyocr or pytesseract.")

# Streamlit UI
st.set_page_config(page_title="Document Scanner & OCR", page_icon="📄", layout="wide")

# Create tabs
tab1, tab2 = st.tabs(["📄 Document Scanner", "📹 Live Video OCR"])

# Tab 1: Document Scanner
with tab1:
    st.title("📄 Document Scanner with Perspective Correction")
    st.markdown("Upload an image of a document (receipt, paper, whiteboard) to automatically detect edges, correct perspective, and enhance it for a clean scanned appearance.")
    
    # Sidebar for options
    st.sidebar.header("Document Scanner Options")
    enhancement_mode = st.sidebar.radio(
        "Enhancement Mode",
        ["Adaptive Threshold (Black & White)", "Grayscale Only", "Color Preserved"],
        key="enhancement_mode"
    )
    
    # File uploader
    uploaded_file = st.file_uploader(
        "Choose an image file",
        type=['jpg', 'jpeg', 'png'],
        help="Upload an image containing a document",
        key="doc_uploader"
    )
    
    if uploaded_file is not None:
        # Read the image
        image = Image.open(uploaded_file)
        
        # Display original image
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("Original Image")
            st.image(image, use_container_width=True)
        
        # Process button
        if st.button("🔍 Scan Document", type="primary", key="scan_btn"):
            with st.spinner("Processing image..."):
                # Process the document
                result, error = scan_document(image, enhancement_mode)
                
                if error:
                    st.error(error)
                    st.info("💡 Tips: Make sure the document has clear edges, good lighting, and contrast with the background.")
                else:
                    with col2:
                        st.subheader("Scanned Document")
                        # Convert for display (Streamlit expects RGB for color images)
                        if len(result.shape) == 3:
                            display_image = cv2.cvtColor(result, cv2.COLOR_BGR2RGB)
                        else:
                            display_image = result
                        st.image(display_image, use_container_width=True)
                    
                    # Download button
                    # Convert numpy array to PIL Image
                    # Handle different image formats
                    if len(result.shape) == 3:
                        # Color image (BGR to RGB conversion needed)
                        result_rgb = cv2.cvtColor(result, cv2.COLOR_BGR2RGB)
                        result_pil = Image.fromarray(result_rgb)
                    else:
                        # Grayscale image
                        result_pil = Image.fromarray(result)
                    
                    # Save to bytes
                    buf = io.BytesIO()
                    result_pil.save(buf, format='PNG')
                    buf.seek(0)
                    
                    st.download_button(
                        label="📥 Download Scanned Document",
                        data=buf,
                        file_name="scanned_document.png",
                        mime="image/png"
                    )
                    
                    st.success("✅ Document scanned successfully!")
    else:
        st.info("👆 Please upload an image file to get started.")
        
        # Show example usage
        with st.expander("ℹ️ How to use"):
            st.markdown("""
            **Steps:**
            1. Upload an image containing a document (receipt, paper, whiteboard, etc.)
            2. Click the "Scan Document" button
            3. The app will automatically:
               - Detect the document edges
               - Correct the perspective
               - Enhance the image for clarity
            4. Download your scanned document
            
            **Tips for best results:**
            - Ensure good lighting
            - Make sure the document has clear edges
            - The document should contrast well with the background
            - Try to capture the entire document in the frame
            """)

# Tab 2: Live Video OCR
with tab2:
    st.title("📹 Live Video Text Recognition & Extraction")
    st.markdown("Use your camera to capture text in real-time. Point your camera at any text (signs, documents, books, etc.) and extract the text instantly.")
    
    # Check if OCR is available
    ocr_available = EASYOCR_AVAILABLE or PYTESSERACT_AVAILABLE
    
    if not ocr_available:
        st.error("⚠️ OCR functionality is not available. Please install an OCR library:")
        st.code("""
# Option 1: Install EasyOCR (recommended)
pip install easyocr

# Option 2: Install pytesseract (requires Tesseract OCR engine)
pip install pytesseract
# Also install Tesseract: https://github.com/tesseract-ocr/tesseract
        """)
        st.stop()
    
    # Sidebar for OCR options
    st.sidebar.header("OCR Options")
    
    # Choose OCR method
    if EASYOCR_AVAILABLE and PYTESSERACT_AVAILABLE:
        ocr_method = st.sidebar.radio(
            "OCR Method",
            ["EasyOCR (Recommended)", "Pytesseract"],
            key="ocr_method"
        )
        use_pytesseract = ocr_method == "Pytesseract"
    elif EASYOCR_AVAILABLE:
        use_pytesseract = False
        st.sidebar.info("Using EasyOCR")
    else:
        use_pytesseract = True
        st.sidebar.info("Using Pytesseract")
    
    if not use_pytesseract:
        show_confidence = st.sidebar.checkbox("Show Confidence Scores", value=False, key="show_conf")
        min_confidence = st.sidebar.slider("Minimum Confidence", 0.0, 1.0, 0.3, 0.1, key="min_conf")
    else:
        show_confidence = False
        min_confidence = 0.0
    
    # Camera input
    camera_image = st.camera_input("Take a picture or use live camera", key="camera_input")
    
    if camera_image is not None:
        # Convert camera image to OpenCV format
        # Streamlit camera_input returns bytes, need to convert to PIL Image first
        img_pil = Image.open(camera_image)
        img_array = np.array(img_pil)
        img_bgr = cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR)
        
        # Initialize OCR reader (only for EasyOCR)
        reader = None
        if not use_pytesseract and EASYOCR_AVAILABLE:
            with st.spinner("Loading OCR model (first time only, this may take a minute)..."):
                try:
                    reader = load_ocr_reader()
                    if reader is None:
                        st.error("Failed to load EasyOCR. Falling back to pytesseract if available.")
                        use_pytesseract = PYTESSERACT_AVAILABLE
                except Exception as e:
                    st.warning(f"EasyOCR loading error: {str(e)}")
                    if PYTESSERACT_AVAILABLE:
                        st.info("Falling back to pytesseract...")
                        use_pytesseract = True
                    else:
                        st.error("No OCR method available. Please install an OCR library.")
                        st.stop()
        
        # Extract text
        with st.spinner("Extracting text from image..."):
            try:
                full_text, text_details, annotated_image = extract_text_from_image(
                    img_bgr, reader, min_confidence, use_pytesseract
                )
            except Exception as e:
                st.error(f"OCR Error: {str(e)}")
                st.stop()
        
        # Display results in columns
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("📸 Captured Image")
            st.image(camera_image, use_container_width=True)
        
        with col2:
            st.subheader("🔍 Text Detection (Annotated)")
            # Convert annotated image to RGB for display
            annotated_rgb = cv2.cvtColor(annotated_image, cv2.COLOR_BGR2RGB)
            st.image(annotated_rgb, use_container_width=True)
        
        # Display extracted text
        st.subheader("📝 Extracted Text")
        
        if full_text.strip():
            # Text area for display
            st.text_area(
                "Extracted Text:",
                value=full_text,
                height=200,
                key="extracted_text",
                label_visibility="collapsed"
            )
            
            # Text details with confidence scores
            if show_confidence and text_details:
                with st.expander("📊 Text Details with Confidence Scores"):
                    for i, item in enumerate(text_details, 1):
                        st.write(f"**{i}. {item['text']}**")
                        st.write(f"   Confidence: {item['confidence']:.2%}")
            
            # Download text button
            text_bytes = full_text.encode('utf-8')
            st.download_button(
                label="📥 Download Text as .txt",
                data=text_bytes,
                file_name="extracted_text.txt",
                mime="text/plain"
            )
            
            # Copy to clipboard button (using JavaScript)
            st.markdown(f"""
            <button onclick="navigator.clipboard.writeText(`{full_text.replace('`', '\\`').replace('$', '\\$')}`)" 
                    style="background-color: #4CAF50; color: white; padding: 10px 20px; border: none; border-radius: 5px; cursor: pointer;">
                📋 Copy to Clipboard
            </button>
            """, unsafe_allow_html=True)
            
            st.success(f"✅ Extracted {len(text_details)} text regions!")
        else:
            st.warning("⚠️ No text detected in the image. Try:")
            st.info("""
            - Ensure the text is clear and in focus
            - Improve lighting conditions
            - Hold the camera steady
            - Make sure text is large enough to read
            - Try different angles
            """)
        
        # Download annotated image
        if text_details:
            annotated_pil = Image.fromarray(annotated_rgb)
            buf_annotated = io.BytesIO()
            annotated_pil.save(buf_annotated, format='PNG')
            buf_annotated.seek(0)
            
            st.download_button(
                label="📥 Download Annotated Image",
                data=buf_annotated,
                file_name="annotated_text_detection.png",
                mime="image/png"
            )
    else:
        st.info("👆 Please allow camera access and take a picture to extract text.")
        
        with st.expander("ℹ️ How to use Live OCR"):
            st.markdown("""
            **Steps:**
            1. Allow camera access when prompted
            2. Point your camera at text (signs, documents, books, screens, etc.)
            3. Take a picture or use the live feed
            4. The app will automatically:
               - Detect text regions in the image
               - Extract all readable text
               - Display text with bounding boxes
            5. Copy or download the extracted text
            
            **Tips for best results:**
            - Ensure good lighting
            - Keep the camera steady
            - Make sure text is in focus
            - Text should be large enough to read
            - Works best with printed text (signs, documents, books)
            - Can also work with handwritten text (may vary)
            
            **Supported Languages:**
            - English (primary)
            - Can be extended to other languages
            """)

# Sidebar for options
st.sidebar.header("Options")
enhancement_mode = st.sidebar.radio(
    "Enhancement Mode",
    ["Adaptive Threshold (Black & White)", "Grayscale Only", "Color Preserved"]
)

# File uploader
uploaded_file = st.file_uploader(
    "Choose an image file",
    type=['jpg', 'jpeg', 'png'],
    help="Upload an image containing a document"
)

if uploaded_file is not None:
    # Read the image
    image = Image.open(uploaded_file)
    
    # Display original image
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("Original Image")
        st.image(image, use_container_width=True)
    
    # Process button
    if st.button("🔍 Scan Document", type="primary"):
        with st.spinner("Processing image..."):
            # Process the document
            result, error = scan_document(image, enhancement_mode)
            
            if error:
                st.error(error)
                st.info("💡 Tips: Make sure the document has clear edges, good lighting, and contrast with the background.")
            else:
                with col2:
                    st.subheader("Scanned Document")
                    # Convert for display (Streamlit expects RGB for color images)
                    if len(result.shape) == 3:
                        display_image = cv2.cvtColor(result, cv2.COLOR_BGR2RGB)
                    else:
                        display_image = result
                    st.image(display_image, use_container_width=True)
                
                # Download button
                # Convert numpy array to PIL Image
                # Handle different image formats
                if len(result.shape) == 3:
                    # Color image (BGR to RGB conversion needed)
                    result_rgb = cv2.cvtColor(result, cv2.COLOR_BGR2RGB)
                    result_pil = Image.fromarray(result_rgb)
                else:
                    # Grayscale image
                    result_pil = Image.fromarray(result)
                
                # Save to bytes
                buf = io.BytesIO()
                result_pil.save(buf, format='PNG')
                buf.seek(0)
                
                st.download_button(
                    label="📥 Download Scanned Document",
                    data=buf,
                    file_name="scanned_document.png",
                    mime="image/png"
                )
                
                st.success("✅ Document scanned successfully!")
else:
    st.info("👆 Please upload an image file to get started.")
    
    # Show example usage
    with st.expander("ℹ️ How to use"):
        st.markdown("""
        **Steps:**
        1. Upload an image containing a document (receipt, paper, whiteboard, etc.)
        2. Click the "Scan Document" button
        3. The app will automatically:
           - Detect the document edges
           - Correct the perspective
           - Enhance the image for clarity
        4. Download your scanned document
        
        **Tips for best results:**
        - Ensure good lighting
        - Make sure the document has clear edges
        - The document should contrast well with the background
        - Try to capture the entire document in the frame
        """)

