import base64
import io

import cv2
import numpy as np
from PIL import Image
from skimage.metrics import structural_similarity as ssim

from image_utils import build_image_data_uri


def opencv_compare_images(
    image1_bytes,
    image2_bytes,
    instructions="",
    base_filename=None,
    comparison_filename=None,
    base_content_type=None,
    comparison_content_type=None,
):
    # Read images from bytes
    image1 = Image.open(io.BytesIO(image1_bytes)).convert("RGB")
    image2 = Image.open(io.BytesIO(image2_bytes)).convert("RGB")

    # Resize to the same size
    image2 = image2.resize(image1.size)

    # Convert to numpy arrays
    img1 = np.array(image1)
    img2 = np.array(image2)

    # Convert to grayscale
    gray1 = cv2.cvtColor(img1, cv2.COLOR_RGB2GRAY)
    gray2 = cv2.cvtColor(img2, cv2.COLOR_RGB2GRAY)

    # Compute SSIM between two images
    score, diff = ssim(gray1, gray2, full=True)
    diff = (diff * 255).astype("uint8")

    # Encode diff image as base64
    diff_pil = Image.fromarray(diff)
    buffered = io.BytesIO()
    diff_pil.save(buffered, format="PNG")
    diff_b64 = base64.b64encode(buffered.getvalue()).decode()

    summary = f"**SSIM Similarity Score:** {score:.4f}\n"
    if score == 1.0:
        summary += "Images are identical."
    else:
        summary += "Images are different. See the difference heatmap on the left."
    if instructions:
        summary += f"\n\n**Custom Instructions:** {instructions}"
    return {
        "summary": summary,
        "provider": "opencv",
        "model_used": "opencv-ssim",
        "ssim_score": score,
        "diff_image_base64": f"data:image/png;base64,{diff_b64}",
        "base_image_name": base_filename,
        "comparison_image_name": comparison_filename,
        "base_image_base64": build_image_data_uri(image1_bytes, base_filename, base_content_type),
        "comparison_image_base64": build_image_data_uri(
            image2_bytes, comparison_filename, comparison_content_type
        ),
    }
