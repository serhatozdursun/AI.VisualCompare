import logging
import os
import time
from http.client import IncompleteRead

import requests
from requests.exceptions import ChunkedEncodingError, ConnectionError, ReadTimeout, RequestException

from image_utils import build_image_data_uri

logger = logging.getLogger(__name__)

HUGGINGFACE_API_URL = (
    "https://api-inference.huggingface.co/models/Salesforce/blip-image-captioning-base"
)
HUGGINGFACE_API_KEY = os.getenv("HUGGINGFACE_API_KEY")
REQUEST_TIMEOUT_SECONDS = 25
RETRY_DELAYS_SECONDS = [1, 2, 4]


def _fetch_huggingface_caption(image_bytes):
    headers = {"Authorization": f"Bearer {HUGGINGFACE_API_KEY}"}
    files = {"image": image_bytes}
    last_exception = None

    for attempt, backoff in enumerate(RETRY_DELAYS_SECONDS, start=1):
        try:
            response = requests.post(
                HUGGINGFACE_API_URL, headers=headers, files=files, timeout=REQUEST_TIMEOUT_SECONDS
            )
            response.raise_for_status()
            data = response.json()

            if not isinstance(data, list) or not data or "generated_text" not in data[0]:
                raise ValueError("Unexpected response structure from Hugging Face inference API")

            return data[0]["generated_text"]

        except (
            IncompleteRead,
            ChunkedEncodingError,
            ConnectionError,
            ReadTimeout,
            ValueError,
        ) as exc:
            last_exception = exc
            logger.warning(
                "Hugging Face request attempt %s failed with transient error: %s",
                attempt,
                exc,
                exc_info=True,
            )
            if attempt == len(RETRY_DELAYS_SECONDS):
                break
            time.sleep(backoff)

        except RequestException as exc:
            logger.error(
                "Hugging Face request failed with non-transient error: %s", exc, exc_info=True
            )
            raise

    if last_exception is not None:
        raise last_exception

    raise RuntimeError("Failed to fetch caption from Hugging Face due to an unknown error")


def huggingface_compare_images(
    image1_bytes,
    image2_bytes,
    instructions="",
    image1_name=None,
    image2_name=None,
    image1_content_type=None,
    image2_content_type=None,
):
    try:
        caption1 = _fetch_huggingface_caption(image1_bytes)
        caption2 = _fetch_huggingface_caption(image2_bytes)

        summary = f"**Image 1 Caption:** {caption1}\n**Image 2 Caption:** {caption2}\n\n"
        if caption1 == caption2:
            summary += "No significant difference detected by BLIP."
        else:
            summary += f"**Difference:** {caption1} vs {caption2}"
        if instructions:
            summary += f"\n\n**Custom Instructions:** {instructions}"

        return {
            "summary": summary,
            "provider": "huggingface",
            "model_used": "Salesforce/blip-image-captioning-base",
            "base_image": image1_name,
            "comparison_image": image2_name,
            "base_image_name": image1_name,
            "comparison_image_name": image2_name,
            "base_image_base64": build_image_data_uri(
                image1_bytes, image1_name, image1_content_type
            ),
            "comparison_image_base64": build_image_data_uri(
                image2_bytes, image2_name, image2_content_type
            ),
        }

    except (
        IncompleteRead,
        ChunkedEncodingError,
        ConnectionError,
        ReadTimeout,
        ValueError,
        RequestException,
        RuntimeError,
    ) as e:
        logger.error(f"Hugging Face comparison transient error: {e}", exc_info=True)
        return {
            "summary": "Unable to complete Hugging Face image comparison due to a network or partial response issue. Please try again.",
            "provider": "huggingface",
            "model_used": "Salesforce/blip-image-captioning-base",
            "base_image": image1_name,
            "comparison_image": image2_name,
            "base_image_name": image1_name,
            "comparison_image_name": image2_name,
            "base_image_base64": build_image_data_uri(
                image1_bytes, image1_name, image1_content_type
            ),
            "comparison_image_base64": build_image_data_uri(
                image2_bytes, image2_name, image2_content_type
            ),
        }
    except Exception as e:
        logger.error(f"Hugging Face comparison error: {e}", exc_info=True)
        return {
            "summary": "An unexpected error occurred while comparing images with Hugging Face. Please try again.",
            "provider": "huggingface",
            "model_used": "Salesforce/blip-image-captioning-base",
            "base_image": image1_name,
            "comparison_image": image2_name,
            "base_image_name": image1_name,
            "comparison_image_name": image2_name,
            "base_image_base64": build_image_data_uri(
                image1_bytes, image1_name, image1_content_type
            ),
            "comparison_image_base64": build_image_data_uri(
                image2_bytes, image2_name, image2_content_type
            ),
        }
