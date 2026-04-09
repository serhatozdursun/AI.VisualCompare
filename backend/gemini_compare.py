import base64
import io
import logging
import os

import google.generativeai as genai
from google.api_core.exceptions import ResourceExhausted, TooManyRequests
from PIL import Image

from image_utils import build_image_data_uri

logger = logging.getLogger(__name__)


class GeminiImageComparer:
    def __init__(self):
        """Initialize Gemini image comparer with API key from environment"""
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise ValueError("GEMINI_API_KEY environment variable not set")

        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel("gemini-2.5-flash")

    def _base64_to_pil(self, base64_string: str) -> Image.Image:
        """Convert base64 string to PIL Image"""
        try:
            # Remove data URL prefix if present
            if "," in base64_string:
                base64_string = base64_string.split(",")[1]

            image_data = base64.b64decode(base64_string)
            return Image.open(io.BytesIO(image_data))
        except Exception as e:
            logger.error(f"Error converting base64 to PIL image: {e}")
            raise ValueError(f"Invalid image data: {str(e)}") from e

    def _file_to_base64(self, file_content: bytes) -> str:
        """Convert file content to base64 string"""
        try:
            return base64.b64encode(file_content).decode("utf-8")
        except Exception as e:
            logger.error(f"Error converting file to base64: {e}")
            raise ValueError(f"Error processing file: {str(e)}") from e

    async def compare_images(
        self,
        image1_content: bytes,
        image2_content: bytes,
        instructions: str = "",
        image1_name: str = None,
        image2_name: str = None,
        image1_content_type: str = None,
        image2_content_type: str = None,
    ) -> dict:
        """
        Compare two images using Gemini AI

        Args:
            image1_content: First image file content
            image2_content: Second image file content
            instructions: Optional custom instructions for the AI

        Returns:
            Dictionary with comparison result
        """
        try:
            # Convert files to base64
            image1_base64 = self._file_to_base64(image1_content)
            image2_base64 = self._file_to_base64(image2_content)

            # Convert base64 to PIL images
            img1 = self._base64_to_pil(image1_base64)
            img2 = self._base64_to_pil(image2_base64)

            # Create detailed prompt for image comparison
            prompt = f"""
            Compare these two images and provide a comprehensive analysis of all differences.

            Focus on identifying:
            1. **Visual Layout Differences**: Changes in positioning, spacing, alignment
            2. **Content Changes**: Text differences, missing or added elements
            3. **Design Elements**: Color changes, font differences, icon updates
            4. **Functional Elements**: Button changes, link updates, interactive elements
            5. **Alert/Message Boxes**: Any notification or message text differences (always highlight these)

            {instructions}

            Please provide your analysis in the following format:

            ## **Visual Differences**
            [List all visual changes with **bold** for important differences]

            ## **Content Changes**
            [List all text and content changes with **bold** for key differences]

            ## **Functional Differences**
            [List any interactive element changes]

            ## **Summary**
            [Overall assessment of the changes]

            Use **bold text** to highlight significant differences and ensure all alert/message box texts are compared and differences are emphasized.
            """

            # Generate comparison using Gemini
            response = self.model.generate_content([prompt, img1, img2])

            if not response.text:
                raise ValueError("No response generated from Gemini")

            return {
                "summary": response.text,
                "model_used": "gemini-pro-vision",
                "provider": "gemini",
                "base_image": image1_name or "image1",
                "comparison_image": image2_name or "image2",
                "base_image_name": image1_name,
                "comparison_image_name": image2_name,
                "base_image_base64": build_image_data_uri(
                    image1_content, image1_name, image1_content_type
                ),
                "comparison_image_base64": build_image_data_uri(
                    image2_content, image2_name, image2_content_type
                ),
            }

        except (ResourceExhausted, TooManyRequests) as e:
            retry_after = getattr(e, "retry_after", None) or 60
            logger.warning(f"Gemini rate limit hit: {e}")
            return {
                "error": True,
                "provider": "gemini",
                "message": "Gemini rate limit reached",
                "retry_after": int(retry_after),
            }

        except Exception as e:
            logger.error(f"Error in Gemini image comparison: {e}", exc_info=True)
            return {
                "error": True,
                "provider": "gemini",
                "message": "Failed to compare images with Gemini service. Please try again later.",
            }
