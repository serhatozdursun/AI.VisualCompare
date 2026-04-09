import logging
import os

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from compare import compare_images
from gemini_compare import GeminiImageComparer
from opencv_compare import opencv_compare_images

# Load environment variables
dotenv_path = os.path.join(os.path.dirname(__file__), ".env")
load_dotenv(dotenv_path, override=True)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="AI.VisualCompare API",
    description="AI-powered image comparison tool using multiple engines including OpenAI, Gemini, and OpenCV",
    version="1.0.0",
)

# Configure CORS - in production, replace "*" with specific origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure this properly for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"error": "Internal server error", "detail": "An unexpected error occurred"},
    )


def validate_file(file: UploadFile, file_type: str) -> None:
    """Validate uploaded file type and size"""
    if not file:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=f"{file_type} file is required"
        )

    # Check file type
    allowed_types = ["image/jpeg", "image/jpg", "image/png", "image/gif", "image/webp"]
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file type. Allowed types: {', '.join(allowed_types)}",
        )

    # Check file size (10MB limit)
    max_size = 10 * 1024 * 1024  # 10MB
    if file.size and file.size > max_size:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File size too large. Maximum size: 10MB",
        )


def validate_environment(provider: str = "openai") -> None:
    """Validate required environment variables"""
    if provider == "openai" and not os.getenv("OPENAI_API_KEY"):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="OpenAI API key not configured",
        )
    elif provider == "gemini" and not os.getenv("GEMINI_API_KEY"):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Gemini API key not configured",
        )


@app.get("/")
async def root():
    """Health check endpoint"""
    return {"message": "Poq Visual Compare API is running", "status": "healthy"}


@app.get("/health")
async def health_check():
    """Detailed health check"""
    try:
        return {
            "status": "healthy",
            "openai_configured": bool(os.getenv("OPENAI_API_KEY")),
            "gemini_configured": bool(os.getenv("GEMINI_API_KEY")),
            "timestamp": "2024-01-01T00:00:00Z",
        }
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "unhealthy", "error": str(e)},
        )


@app.post("/compare")
async def compare(
    base: UploadFile = File(...), comparison: UploadFile = File(...), instructions: str = Form("")
):
    """
    Compare two images using OpenAI AI analysis (default)

    Args:
        base: First image file
        comparison: Second image file to compare against
        instructions: Optional custom instructions for the AI

    Returns:
        JSON response with AI analysis summary
    """
    try:
        # Validate environment
        validate_environment("openai")

        # Validate files
        validate_file(base, "Base")
        validate_file(comparison, "Comparison")

        logger.info(
            f"Processing OpenAI comparison request: {base.filename} vs {comparison.filename}"
        )

        # Perform comparison
        result = await compare_images(base, comparison)

        logger.info("OpenAI comparison completed successfully")
        return result

    except HTTPException:
        # Re-raise HTTP exceptions as they're already properly formatted
        raise
    except Exception as e:
        logger.error(f"Error during image comparison: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to compare images: {str(e)}",
        ) from e


@app.post("/compare-gemini")
async def compare_gemini(
    base: UploadFile = File(...), comparison: UploadFile = File(...), instructions: str = Form("")
):
    """
    Compare two images using Google Gemini AI analysis

    Args:
        base: First image file
        comparison: Second image file to compare against
        instructions: Optional custom instructions for the AI

    Returns:
        JSON response with AI analysis summary
    """
    try:
        # Validate environment
        validate_environment("gemini")

        # Validate files
        validate_file(base, "Base")
        validate_file(comparison, "Comparison")

        logger.info(
            f"Processing Gemini comparison request: {base.filename} vs {comparison.filename}"
        )

        # Read file contents
        base_data = await base.read()
        comparison_data = await comparison.read()

        # Perform comparison with Gemini
        comparer = GeminiImageComparer()
        result = await comparer.compare_images(
            base_data,
            comparison_data,
            instructions,
            image1_name=base.filename,
            image2_name=comparison.filename,
            image1_content_type=base.content_type,
            image2_content_type=comparison.content_type,
        )

        # If the comparer returned an error response, return it as-is
        if result.get("error"):
            logger.warning(f"Gemini comparison returned error: {result.get('message')}")
            return result

        logger.info("Gemini comparison completed successfully")
        return result

    except HTTPException:
        # Re-raise HTTP exceptions as they're already properly formatted
        raise
    except Exception as e:
        logger.error(f"Error during Gemini image comparison: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Gemini service error. Please try again later.",
        ) from e


@app.post("/compare/validate")
async def validate_files(
    base: UploadFile | None = File(None), comparison: UploadFile | None = File(None)
):
    """
    Validate uploaded files without performing comparison

    Args:
        base: First image file (optional)
        comparison: Second image file (optional)

    Returns:
        JSON response with validation results
    """
    try:
        validation_results = {
            "base_file": {"valid": False, "errors": []},
            "comparison_file": {"valid": False, "errors": []},
        }

        # Validate base file
        if base:
            try:
                validate_file(base, "Base")
                validation_results["base_file"]["valid"] = True
            except HTTPException as e:
                validation_results["base_file"]["errors"].append(e.detail)

        # Validate comparison file
        if comparison:
            try:
                validate_file(comparison, "Comparison")
                validation_results["comparison_file"]["valid"] = True
            except HTTPException as e:
                validation_results["comparison_file"]["errors"].append(e.detail)

        return {
            "validation_results": validation_results,
            "all_valid": all(result["valid"] for result in validation_results.values()),
        }

    except Exception as e:
        logger.error(f"Error during file validation: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to validate files: {str(e)}",
        ) from e


@app.post("/compare-opencv")
async def compare_opencv(
    base: UploadFile = File(...), comparison: UploadFile = File(...), instructions: str = Form("")
):
    try:
        validate_file(base, "Base")
        validate_file(comparison, "Comparison")
        logger.info(
            f"Processing OpenCV comparison request: {base.filename} vs {comparison.filename}"
        )
        base_data = await base.read()
        comparison_data = await comparison.read()
        result = opencv_compare_images(
            base_data,
            comparison_data,
            instructions,
            base_filename=base.filename,
            comparison_filename=comparison.filename,
            base_content_type=base.content_type,
            comparison_content_type=comparison.content_type,
        )
        logger.info("OpenCV comparison completed successfully")
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error during OpenCV image comparison: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to compare images with OpenCV: {str(e)}",
        ) from e
