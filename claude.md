# claude.md

## Project: AI.VisualCompare

AI.VisualCompare is an open-source visual comparison / visual regression
tool designed to compare two images using both pixel-based algorithms
and AI models.

The project was originally created as a Proof of Concept for a company,
but it is now being improved and maintained as a community-driven
open-source project.

The goal is to provide developers, QA engineers, and designers with an
easy way to compare UI screenshots and detect visual differences using
both traditional computer vision and modern AI models.

------------------------------------------------------------------------

# Project Architecture

The project contains two main layers:

  Layer         Stack                          Location
  ------------- ------------------------------ -------------------
  Backend API   Python · FastAPI · Uvicorn     backend/
  Frontend UI   React 19 · TypeScript · Vite   image-compare-ui/

The backend exposes multiple comparison engines such as:

-   OpenCV (pixel-level diff)
-   AI-based comparison engines (OpenAI, Gemini)

The frontend allows users to:

-   upload two images
-   select a comparison engine
-   view the visual diff result

A helper script `start.sh` launches both backend and frontend together.

------------------------------------------------------------------------

# Repository Layout

    AI.VisualCompare/
    ├── backend/
    │   ├── main.py
    │   ├── compare.py
    │   ├── opencv_compare.py
    │   ├── gemini_compare.py
    │   ├── requirements.txt
    │   ├── .env.example
    │   └── main.py.backup
    │
    ├── image-compare-ui/
    │   ├── src/
    │   │   ├── App.tsx
    │   │   ├── components/
    │   │   │   └── ImageUploader.tsx
    │   │   └── main.tsx
    │   ├── package.json
    │   ├── vite.config.ts
    │   └── tsconfig*.json
    │
    ├── package.json
    ├── start.sh
    └── yarn.lock

------------------------------------------------------------------------

# Development Setup

## Backend

``` bash
cd backend

python -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt

cp .env.example .env
# add your API keys

uvicorn main:app --reload --port 8000
```

## Frontend

``` bash
cd image-compare-ui

yarn install
yarn dev
```

Frontend runs at:

    http://localhost:5173

------------------------------------------------------------------------

## Run Both Services

``` bash
./start.sh
```

------------------------------------------------------------------------

# Environment Variables

All secrets must live inside:

    backend/.env

Never commit `.env` files.

Use `.env.example` as the template.

Expected keys:

    OPENAI_API_KEY
    GOOGLE_API_KEY
    REPLICATE_API_TOKEN

Rule:

**Never hardcode secrets in source code.**

Always load values using:

``` python
os.getenv()
```

or

    python-dotenv

------------------------------------------------------------------------

# Backend Conventions (Python / FastAPI)

Python version:

    3.11+

Formatting:

    black
    line length = 100

Linting:

    ruff

Typing:

All functions must include **type hints**.

Architecture rules:

-   FastAPI routes are defined in `main.py`
-   Business logic must live in dedicated modules
-   Each comparison engine must live in its own file

Example:

    opencv_compare.py
    gemini_compare.py

Never merge multiple engines into one file.

Error handling:

Always raise meaningful exceptions.

Example:

``` python
raise HTTPException(status_code=500, detail="Comparison failed")
```

Never return raw stack traces to the client.

Dependencies:

All dependencies must be **version pinned**.

Example:

    fastapi==0.115.0

------------------------------------------------------------------------

# Adding a New Comparison Engine

Steps:

1.  Create a new module

```{=html}
<!-- -->
```
    backend/<provider>_compare.py

Example:

    openai_compare.py

2.  Expose one public function

``` python
def compare(image_a: bytes, image_b: bytes) -> dict
```

3.  Register the engine in

```{=html}
<!-- -->
```
    compare.py

4.  Add the route in

```{=html}
<!-- -->
```
    main.py

5.  Update

```{=html}
<!-- -->
```
    .env.example

if new API keys are required.

------------------------------------------------------------------------

# Frontend Conventions (React / TypeScript)

Package manager:

    yarn

Never use:

    npm install

React version:

    React 19

TypeScript:

    strict mode enabled

Rules:

-   Avoid `any`
-   If unavoidable, document the reason

Component rules:

-   PascalCase file names
-   One component per file

Example:

    ImageUploader.tsx

Styling:

Currently plain CSS.

Do not introduce new styling frameworks without discussion.

HTTP requests:

Use:

    axios
