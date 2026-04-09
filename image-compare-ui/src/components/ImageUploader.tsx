import React, { useState, useCallback, useEffect } from 'react'
import axios, { AxiosError } from 'axios'
import ReactMarkdown from 'react-markdown'

interface ComparisonResult {
  summary?: string
  provider?: string
  model_used?: string
  tokens_used?: number
  base_image?: string
  comparison_image?: string
  base_image_name?: string
  comparison_image_name?: string
  base_image_base64?: string
  comparison_image_base64?: string
  diff_image_base64?: string
  ssim_score?: number
  error?: boolean
  message?: string
  retry_after?: number
}

interface ValidationError {
  field: string
  message: string
}

interface ErrorResponse {
  detail?: string
  message?: string
}

interface AIProvider {
  id: string
  name: string
  description: string
  pricing: string
  endpoint: string
}

const API_URL = 'http://localhost:8000'

// File validation constants
const MAX_FILE_SIZE = 10 * 1024 * 1024 // 10MB
const ALLOWED_TYPES = ['image/jpeg', 'image/jpg', 'image/png', 'image/gif', 'image/webp']

const ALL_PROVIDERS: AIProvider[] = [
  {
    id: 'openai',
    name: 'OpenAI GPT-4 Vision',
    description: 'High-quality AI analysis with excellent visual understanding',
    pricing: 'Paid - $0.01-0.03 per image',
    endpoint: '/compare',
  },
  {
    id: 'gemini',
    name: 'Google Gemini Pro Vision',
    description: 'Free AI analysis with good visual reasoning capabilities',
    pricing: 'Free - 1500 requests/day',
    endpoint: '/compare-gemini',
  },
  {
    id: 'opencv',
    name: 'Classic (OpenCV SSIM)',
    description: 'Fast, local, non-AI pixel/structural comparison',
    pricing: 'Free - local',
    endpoint: '/compare-opencv',
  },
]

const ImageUploader: React.FC = () => {
  const [baseImage, setBaseImage] = useState<File | null>(null)
  const [comparisonImage, setComparisonImage] = useState<File | null>(null)
  const [basePreview, setBasePreview] = useState<string | null>(null)
  const [comparisonPreview, setComparisonPreview] = useState<string | null>(null)
  const [result, setResult] = useState<ComparisonResult | null>(null)
  const [loading, setLoading] = useState<boolean>(false)
  const [error, setError] = useState<string | null>(null)
  const [validationErrors, setValidationErrors] = useState<ValidationError[]>([])
  const [userInstructions, setUserInstructions] = useState<string>('')
  const [selectedProvider, setSelectedProvider] = useState<string>('openai')
  const [previewMode, setPreviewMode] = useState<'base' | 'comparison'>('base')
  const [diffImageError, setDiffImageError] = useState(false)
  const [retryCountdown, setRetryCountdown] = useState<number | null>(null)

  const validateFile = useCallback((file: File, fieldName: string): ValidationError | null => {
    // Check file type
    if (!ALLOWED_TYPES.includes(file.type)) {
      return {
        field: fieldName,
        message: `Invalid file type. Allowed types: ${ALLOWED_TYPES.join(', ')}`,
      }
    }

    // Check file size
    if (file.size > MAX_FILE_SIZE) {
      return {
        field: fieldName,
        message: `File size too large. Maximum size: ${MAX_FILE_SIZE / (1024 * 1024)}MB`,
      }
    }

    // Check if file is empty
    if (file.size === 0) {
      return {
        field: fieldName,
        message: 'File is empty',
      }
    }

    return null
  }, [])

  const processFile = useCallback(
    (file: File, fieldName: string) => {
      const validationError = validateFile(file, fieldName)
      if (validationError) {
        setValidationErrors([validationError])
        return
      }

      if (fieldName === 'base') {
        setBaseImage(file)
        setBasePreview((previous) => {
          if (previous) URL.revokeObjectURL(previous)
          return URL.createObjectURL(file)
        })
      } else {
        setComparisonImage(file)
        setComparisonPreview((previous) => {
          if (previous) URL.revokeObjectURL(previous)
          return URL.createObjectURL(file)
        })
      }
    },
    [validateFile]
  )

  const handleFileChange = useCallback(
    (event: React.ChangeEvent<HTMLInputElement>, fieldName: string) => {
      const file = event.target.files?.[0] || null
      setError(null)
      setValidationErrors([])

      if (file) {
        processFile(file, fieldName)
      }
    },
    [processFile]
  )

  const handleFileDrop = useCallback(
    (event: React.DragEvent<HTMLLabelElement>, fieldName: string) => {
      event.preventDefault()
      event.stopPropagation()
      const file = event.dataTransfer.files?.[0] || null
      setError(null)
      setValidationErrors([])

      if (file) {
        processFile(file, fieldName)
      }
    },
    [processFile]
  )

  const validateForm = useCallback((): boolean => {
    const errors: ValidationError[] = []

    if (!baseImage) {
      errors.push({ field: 'base', message: 'Base image is required' })
    }

    if (!comparisonImage) {
      errors.push({ field: 'comparison', message: 'Comparison image is required' })
    }

    setValidationErrors(errors)
    return errors.length === 0
  }, [baseImage, comparisonImage])

  const getErrorMessage = useCallback((error: AxiosError): string => {
    if (error.response) {
      const status = error.response.status
      const data = error.response.data as ErrorResponse

      switch (status) {
        case 400:
          return data?.detail || 'Invalid request. Please check your files.'
        case 401:
          return 'Unauthorized. Please check your API configuration.'
        case 402:
          return 'API quota exceeded. Please check your OpenAI account.'
        case 429:
          return 'Rate limit exceeded. Please try again later.'
        case 500:
          return data?.detail || 'Server error. Please try again.'
        case 504:
          return 'Request timed out. Please try again.'
        default:
          return data?.detail || `Error ${status}: ${error.message}`
      }
    } else if (error.request) {
      return 'Network error. Please check your connection and try again.'
    } else {
      return error.message || 'An unexpected error occurred.'
    }
  }, [])

  const handleSubmit = async () => {
    if (!validateForm()) {
      return
    }

    if (!baseImage || !comparisonImage) {
      setError('Please select both images')
      return
    }

    const formData = new FormData()
    formData.append('base', baseImage)
    formData.append('comparison', comparisonImage)
    if (userInstructions.trim()) {
      formData.append('instructions', userInstructions.trim())
    }

    try {
      setLoading(true)
      setError(null)
      setResult(null)
      setValidationErrors([])

      const selectedProviderData = ALL_PROVIDERS.find((p) => p.id === selectedProvider)
      const endpoint = selectedProviderData?.endpoint || '/compare'

      const response = await axios.post<ComparisonResult>(`${API_URL}${endpoint}`, formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
        timeout: 120000, // 2 minutes timeout
      })

      setResult(response.data)
    } catch (error) {
      console.error('Comparison error:', error)

      if (axios.isAxiosError(error)) {
        setError(getErrorMessage(error))
      } else {
        setError('An unexpected error occurred. Please try again.')
      }
    } finally {
      setLoading(false)
    }
  }

  const handleReset = () => {
    if (basePreview) {
      URL.revokeObjectURL(basePreview)
    }
    if (comparisonPreview) {
      URL.revokeObjectURL(comparisonPreview)
    }

    setBaseImage(null)
    setComparisonImage(null)
    setBasePreview(null)
    setComparisonPreview(null)
    setResult(null)
    setError(null)
    setValidationErrors([])
    setUserInstructions('')
    setSelectedProvider('openai')
    // Reset file inputs
    const fileInputs = document.querySelectorAll(
      'input[type="file"]'
    ) as NodeListOf<HTMLInputElement>
    fileInputs.forEach((input) => (input.value = ''))
  }

  useEffect(() => {
    return () => {
      if (basePreview) {
        URL.revokeObjectURL(basePreview)
      }
      if (comparisonPreview) {
        URL.revokeObjectURL(comparisonPreview)
      }
    }
  }, [basePreview, comparisonPreview])

  useEffect(() => {
    setDiffImageError(false)
  }, [result])

  const buildDataUrl = (base64Value: string): string => {
    if (base64Value.startsWith('data:')) {
      return base64Value
    }

    return `data:image/png;base64,${base64Value}`
  }

  const getFieldError = (fieldName: string): string | null => {
    const error = validationErrors.find((err) => err.field === fieldName)
    return error?.message || null
  }

  const isOpenCV = result?.provider === 'opencv' || selectedProvider === 'opencv'
  const previewTitle = isOpenCV ? 'Visual Diff Preview' : 'Image Preview'
  const baseResultImageSrc = result?.base_image_base64 || basePreview || ''
  const comparisonResultImageSrc = result?.comparison_image_base64 || comparisonPreview || ''
  const activePreviewSrc =
    previewMode === 'comparison' ? comparisonResultImageSrc : baseResultImageSrc
  const activePreviewLabel = previewMode === 'comparison' ? 'Comparison Image' : 'Base Image'

  useEffect(() => {
    setPreviewMode('base')
  }, [selectedProvider, result])

  useEffect(() => {
    // Handle retry countdown for rate limit errors
    if (retryCountdown === null || retryCountdown <= 0) {
      return
    }

    const timer = setTimeout(() => {
      setRetryCountdown(retryCountdown - 1)
    }, 1000)

    return () => clearTimeout(timer)
  }, [retryCountdown])

  useEffect(() => {
    // Set retry countdown when result has retry_after
    if (result && result.retry_after && retryCountdown === null) {
      setRetryCountdown(result.retry_after)
    }
  }, [result, retryCountdown])

  return (
    <div className="image-uploader">
      <h2>AI-Powered Image Comparison</h2>

      {/* AI Provider Selection */}
      <div className="provider-selection">
        <h3>Select Comparison Engine</h3>
        <div className="provider-grid">
          {ALL_PROVIDERS.map((provider) => (
            <div
              key={provider.id}
              className={`provider-card ${selectedProvider === provider.id ? 'selected' : ''}`}
              onClick={() => setSelectedProvider(provider.id)}
            >
              <div className="provider-header">
                <h4>{provider.name}</h4>
                <div
                  className={`provider-badge ${provider.pricing.includes('Free') ? 'free' : 'paid'}`}
                >
                  {provider.pricing.includes('Free') ? 'FREE' : 'PAID'}
                </div>
              </div>
              <p className="provider-description">{provider.description}</p>
              <p className="provider-pricing">{provider.pricing}</p>
            </div>
          ))}
        </div>
      </div>

      {/* Instructions Input */}
      <div className="instructions-section">
        <label htmlFor="instructions">Custom Instructions (Optional):</label>
        <textarea
          id="instructions"
          value={userInstructions}
          onChange={(e) => setUserInstructions(e.target.value)}
          placeholder="Add any specific instructions for the AI analysis..."
          rows={3}
        />
      </div>

      {/* File Upload Section */}
      <div className="upload-section">
        <div className="file-drop-group">
          <label
            htmlFor="base-image"
            className={`file-dropzone ${baseImage ? 'has-file' : ''}`}
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => handleFileDrop(e, 'base')}
          >
            <div className="file-drop-icon">📁</div>
            <div className="file-drop-copy">
              <strong>Base Image</strong>
              <span>Drop image here or click to browse</span>
            </div>
            {baseImage && (
              <div className="file-preview">
                {basePreview && <img src={basePreview} alt="Base preview" />}
                <span className="file-name">{baseImage.name}</span>
              </div>
            )}
            <input
              id="base-image"
              type="file"
              accept="image/*"
              onChange={(e) => handleFileChange(e, 'base')}
            />
          </label>
          {getFieldError('base') && <span className="error">{getFieldError('base')}</span>}
        </div>

        <div className="file-drop-group">
          <label
            htmlFor="comparison-image"
            className={`file-dropzone ${comparisonImage ? 'has-file' : ''}`}
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => handleFileDrop(e, 'comparison')}
          >
            <div className="file-drop-icon">📁</div>
            <div className="file-drop-copy">
              <strong>Comparison Image</strong>
              <span>Drop image here or click to browse</span>
            </div>
            {comparisonImage && (
              <div className="file-preview">
                {comparisonPreview && <img src={comparisonPreview} alt="Comparison preview" />}
                <span className="file-name">{comparisonImage.name}</span>
              </div>
            )}
            <input
              id="comparison-image"
              type="file"
              accept="image/*"
              onChange={(e) => handleFileChange(e, 'comparison')}
            />
          </label>
          {getFieldError('comparison') && (
            <span className="error">{getFieldError('comparison')}</span>
          )}
        </div>
      </div>

      {/* Action Buttons */}
      <div className="button-group">
        <button
          onClick={handleSubmit}
          disabled={loading || !baseImage || !comparisonImage}
          className="submit-button"
        >
          {loading ? 'Comparing...' : 'Compare Images'}
        </button>
        <button onClick={handleReset} className="reset-button">
          Reset
        </button>
      </div>

      {/* Loader Spinner */}
      {loading && (
        <div className="loading-state">
          <div className="spinner" role="status" aria-label="Loading"></div>
          <p>Comparing images, please wait...</p>
        </div>
      )}
      {/* Error Display */}
      {error && (
        <div className="error-message">
          <strong>Error:</strong> {error}
        </div>
      )}

      {/* Results Display */}
      {result && (
        <>
          {result.error ? (
            <div className="error-message" style={{ marginTop: '2rem' }}>
              <strong>{result.message || 'An error occurred'}</strong>
              {result.retry_after && retryCountdown !== null && retryCountdown > 0 && (
                <div style={{ marginTop: '0.75rem', fontSize: '0.9rem' }}>
                  Try again in <strong>{retryCountdown}s</strong>
                </div>
              )}
            </div>
          ) : (
            <div className={`comparison-result ${isOpenCV ? 'opencv-mode' : 'ai-mode'}`}>
              <h3>Comparison Result</h3>
              <div className="comparison-result-grid">
                <div className="comparison-preview-column">
                  <div className="placeholder-card diff-preview">
                    <div className="placeholder-label">{previewTitle}</div>
                    {isOpenCV ? (
                      result.diff_image_base64 && !diffImageError ? (
                        <div className="visual-diff-container">
                          <img
                            src={buildDataUrl(result.diff_image_base64)}
                            alt="Visual diff preview"
                            onError={() => setDiffImageError(true)}
                          />
                        </div>
                      ) : (
                        <p className="placeholder-copy">
                          {diffImageError
                            ? 'The diff preview could not be rendered. Please try again with a different image or check the backend output.'
                            : 'Visual diff preview will appear here once the comparison is complete.'}
                        </p>
                      )
                    ) : (
                      <>
                        <div className="preview-switcher">
                          <button
                            type="button"
                            className={`preview-toggle-button ${previewMode === 'base' ? 'active' : ''}`}
                            onClick={() => setPreviewMode('base')}
                          >
                            Base Image
                          </button>
                          <button
                            type="button"
                            className={`preview-toggle-button ${previewMode === 'comparison' ? 'active' : ''}`}
                            onClick={() => setPreviewMode('comparison')}
                          >
                            Comparison Image
                          </button>
                        </div>
                        <div className="image-preview">
                          {activePreviewSrc ? (
                            <img src={activePreviewSrc} alt={`${activePreviewLabel} preview`} />
                          ) : (
                            <p className="placeholder-copy">
                              Upload both images and compare to preview the selected image here.
                            </p>
                          )}
                          <p className="preview-note">Showing: {activePreviewLabel}</p>
                        </div>
                      </>
                    )}
                  </div>
                  {isOpenCV && (
                    <div className="placeholder-card score-preview score-card">
                      <div className="placeholder-label">Similarity Score</div>
                      <div className="score-badge">
                        {result.ssim_score !== undefined && result.ssim_score !== null
                          ? result.ssim_score.toFixed(4)
                          : 'N/A'}
                      </div>
                    </div>
                  )}
                </div>
                <div className="placeholder-card analysis-preview">
                  <div className="placeholder-label">AI analysis text</div>
                  <div className="result-summary">
                    <ReactMarkdown>{result.summary || ''}</ReactMarkdown>
                  </div>
                  {result.provider && <p className="result-meta-note">Source: {result.provider}</p>}
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  )
}

export default ImageUploader
