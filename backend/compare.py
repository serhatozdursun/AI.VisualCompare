import base64
import logging
import os
import tempfile
import traceback
from typing import Any

from fastapi import HTTPException, status
from openai import OpenAI

from image_utils import build_image_data_uri

# Configure logging
logger = logging.getLogger(__name__)


# Initialize OpenAI client with error handling
def get_openai_client() -> OpenAI:
    """Initialize and return OpenAI client with proper error handling"""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="OpenAI API key not configured",
        )

    try:
        return OpenAI(api_key=api_key)
    except Exception as e:
        logger.error(f"Failed to initialize OpenAI client: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to initialize AI service",
        ) from e


def cleanup_temp_files(*file_paths: str) -> None:
    """Safely cleanup temporary files"""
    for file_path in file_paths:
        try:
            if file_path and os.path.exists(file_path):
                os.unlink(file_path)
                logger.debug(f"Cleaned up temporary file: {file_path}")
        except Exception as e:
            logger.warning(f"Failed to cleanup temporary file {file_path}: {e}")


def validate_image_data(image_data: bytes, filename: str) -> None:
    """Validate image data integrity"""
    if not image_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=f"Empty file: {filename}"
        )

    if len(image_data) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=f"File contains no data: {filename}"
        )

    # Basic image format validation (check for common image headers)
    image_headers = {
        b"\xff\xd8\xff": "JPEG",
        b"\x89PNG\r\n\x1a\n": "PNG",
        b"GIF87a": "GIF",
        b"GIF89a": "GIF",
        b"RIFF": "WEBP",
    }

    is_valid_image = any(image_data.startswith(header) for header in image_headers.keys())
    if not is_valid_image:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid image format: {filename}"
        )


async def compare_images(base, comparison) -> dict[str, Any]:
    """
    Compare two images using OpenAI GPT-4 Vision API

    Args:
        base: First image file (UploadFile)
        comparison: Second image file (UploadFile)

    Returns:
        Dictionary containing comparison results

    Raises:
        HTTPException: For various error conditions
    """
    temp_files = []

    try:
        # Initialize OpenAI client
        client = get_openai_client()

        # Read and validate base image
        logger.info(f"Processing base image: {base.filename}")
        base_data = await base.read()
        validate_image_data(base_data, base.filename)

        # Read and validate comparison image
        logger.info(f"Processing comparison image: {comparison.filename}")
        comparison_data = await comparison.read()
        validate_image_data(comparison_data, comparison.filename)

        # Create temporary files
        with (
            tempfile.NamedTemporaryFile(delete=False, suffix=f"_{base.filename}") as tmp1,
            tempfile.NamedTemporaryFile(delete=False, suffix=f"_{comparison.filename}") as tmp2,
        ):

            temp_files.extend([tmp1.name, tmp2.name])

            # Write data to temporary files
            tmp1.write(base_data)
            tmp2.write(comparison_data)
            tmp1.flush()
            tmp2.flush()

            # Read files and encode to base64
            with open(tmp1.name, "rb") as f1, open(tmp2.name, "rb") as f2:
                img_b64_1 = base64.b64encode(f1.read()).decode("utf-8")
                img_b64_2 = base64.b64encode(f2.read()).decode("utf-8")

        # Prepare the prompt for OpenAI
        prompt = """
        You are a QA professional tasked with comparing two images. Your focus should be on identifying and highlighting all visual differences between the two images, while EXCLUDING specific dynamic content that should be ignored.

        **ALERT/NOTIFICATION/MESSAGE BOXES:**
        - If there are alert, notification, or message boxes, compare their text content as well as their visual style.
        - If the text inside these boxes is different, clearly highlight and bold the differences in your response (e.g., **Alert text is different: 'A' vs 'B'**).

        **CONTENT TO IGNORE (NOT CONSIDERED AS DIFFERENCES):**
        - Product names, titles, and descriptions
        - Prices and currency amounts
        - Quantities and stock levels
        - Native phone time and date displays
        - Network signal strength indicators
        - Battery levels
        - Dynamic promotional content
        - Product availability status (in stock, out of stock, etc.)
        - Delivery method information
        - Savings amounts and promotional discounts

        **VISUAL DIFFERENCES TO FOCUS ON:**
        - Layout changes and positioning
        - Missing or added UI elements
        - Color scheme changes, including:
          - **Background color** differences across sections or components
          - **Button color** changes (normal, hover, and disabled states)
          - **Text color** changes (especially for headings, labels, and alert content)
          - **Icon color** differences (filled vs. outline, or color changes)
          - **Alert/message box background or border color** changes
        - Button styles and appearances
        - Navigation bar differences
        - Alert box types and colors (and their text, as above)
        - Font styles and typography changes
        - Spacing and padding differences
        - Background color changes
        - Border and shadow differences
        - Icon changes or additions

        **FORMATTING INSTRUCTIONS:**
        - Use **bold text** for any text that starts and ends with ** (e.g., **"HOT TOPIC"** should appear as **"HOT TOPIC"**)
        - If alert/message box text is different, show both texts and bold the difference
        - Structure your response with clear sections
        - Be specific about what elements are different
        - Focus on the visual appearance, except for alert/message box text, which should be compared

        Please provide a clear, structured analysis of the visual and alert/message box text differences found, excluding the dynamic content mentioned above.
        """

        logger.info("Sending request to OpenAI API")

        # Make API call to OpenAI
        try:
            response = client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {"url": f"data:image/jpeg;base64,{img_b64_1}"},
                            },
                            {
                                "type": "image_url",
                                "image_url": {"url": f"data:image/jpeg;base64,{img_b64_2}"},
                            },
                        ],
                    }
                ],
                max_tokens=500,
                timeout=60,  # 60 second timeout
            )

            logger.info("Successfully received response from OpenAI")

            # Extract and validate response
            if not response.choices or not response.choices[0].message:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Invalid response from AI service",
                )

            summary = response.choices[0].message.content

            if not summary or summary.strip() == "":
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Empty response from AI service",
                )

            return {
                "summary": summary,
                "provider": "openai",
                "model_used": "gpt-4o",
                "tokens_used": response.usage.total_tokens if response.usage else None,
                "base_image": base.filename,
                "comparison_image": comparison.filename,
                "base_image_name": base.filename,
                "comparison_image_name": comparison.filename,
                "base_image_base64": build_image_data_uri(
                    base_data, base.filename, base.content_type
                ),
                "comparison_image_base64": build_image_data_uri(
                    comparison_data, comparison.filename, comparison.content_type
                ),
            }

        except Exception as api_error:
            logger.error(f"OpenAI API error: {api_error}")

            # Handle specific OpenAI errors
            if "rate_limit" in str(api_error).lower():
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="API rate limit exceeded. Please try again later.",
                ) from api_error
            elif "quota" in str(api_error).lower():
                raise HTTPException(
                    status_code=status.HTTP_402_PAYMENT_REQUIRED,
                    detail="API quota exceeded. Please check your OpenAI account.",
                ) from api_error
            elif "timeout" in str(api_error).lower():
                raise HTTPException(
                    status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                    detail="Request timed out. Please try again.",
                ) from api_error
            else:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"AI service error: {str(api_error)}",
                ) from api_error

    except HTTPException:
        # Re-raise HTTP exceptions as they're already properly formatted
        raise
    except Exception as e:
        logger.error(f"Unexpected error during image comparison: {e}")
        logger.error(f"Traceback: {traceback.format_exc()}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An unexpected error occurred: {str(e)}",
        ) from e
    finally:
        # Always cleanup temporary files
        cleanup_temp_files(*temp_files)
