# backend/server.py
#003_0_002 old

"""
FastAPI server for signature verification.

- Loads backbone_embedding.keras once at startup and reuses it.
- Optionally loads pair_siamese.keras and cohort_embs.npy if present in models dir.
- Endpoints:
    POST /register          (form: user_id, images...)      -> save images
    GET  /users                                      -> list users
    GET  /user/{user_id}/genuine                     -> list genuine image URLs
    POST /verify            (form: user_id, test_image, tta, use_pair, use_cohort)
                                                    -> verify and return result
    GET  /health                                      -> readiness
"""
import os
import sys
import time
import asyncio
from typing import List, Optional

from fastapi import FastAPI, File, UploadFile, Form, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import uvicorn
import numpy as np
import tensorflow as tf

# add scripts folder so we can import verify.verify_with_loaded_model
BASE_DIR = os.path.dirname(__file__)
SCRIPTS_DIR = os.path.join(BASE_DIR, "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.append(SCRIPTS_DIR)

# Import the verification function (should be implemented in backend/scripts/verify.py)
from verify import verify_with_loaded_model  # noqa: E402

# Model / dataset paths
DATASET_DIR = os.path.join(BASE_DIR, "dataset")
MODELS_DIR = os.path.join(BASE_DIR, "models")
BACKBONE_MODEL_PATH = os.path.join(MODELS_DIR, "backbone_embedding.keras")
PAIR_MODEL_PATH = os.path.join(MODELS_DIR, "pair_siamese.keras")     # optional
COHORT_EMB_PATH = os.path.join(MODELS_DIR, "cohort_embs.npy")       # optional

# ensure dataset & models dirs exist
os.makedirs(DATASET_DIR, exist_ok=True)
os.makedirs(MODELS_DIR, exist_ok=True)

app = FastAPI(title="Signature Verifier API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # adjust for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve saved dataset images at /uploads/<user>/...
app.mount("/uploads", StaticFiles(directory=DATASET_DIR), name="uploads")

# Globals to hold loaded models/embeddings
EMB_MODEL: Optional[tf.keras.Model] = None
PAIR_MODEL: Optional[tf.keras.Model] = None
COHORT_EMBS: Optional[np.ndarray] = None

def safe_filename(filename: str) -> str:
    """Return a filesystem-safe basename for uploaded files."""
    return os.path.basename(filename)

@app.on_event("startup")
def load_models_at_startup():
    """
    Load embedding backbone (required) and optional pair model/cohort if available.
    """
    global EMB_MODEL, PAIR_MODEL, COHORT_EMBS

    if not os.path.exists(BACKBONE_MODEL_PATH):
        raise RuntimeError(f"Backbone model not found at {BACKBONE_MODEL_PATH}. Place backbone_embedding.keras there.")
    print("[startup] Loading backbone embedding model...")
    EMB_MODEL = tf.keras.models.load_model(BACKBONE_MODEL_PATH, compile=False)
    print("[startup] Backbone model loaded.")

    # Pair model (optional)
    if os.path.exists(PAIR_MODEL_PATH):
        try:
            print("[startup] Loading pair model (optional)...")
            PAIR_MODEL = tf.keras.models.load_model(PAIR_MODEL_PATH, compile=False)
            print("[startup] Pair model loaded.")
        except Exception as e:
            print(f"[startup] Warning: failed to load pair model ({PAIR_MODEL_PATH}): {e}")
            PAIR_MODEL = None

    # Cohort embeddings (optional)
    if os.path.exists(COHORT_EMB_PATH):
        try:
            COHORT_EMBS = np.load(COHORT_EMB_PATH)
            # ensure it's float32 and normalized (optional)
            if COHORT_EMBS.dtype != np.float32:
                COHORT_EMBS = COHORT_EMBS.astype(np.float32)
            print(f"[startup] Loaded cohort embeddings from {COHORT_EMB_PATH}, shape={COHORT_EMBS.shape}")
        except Exception as e:
            print(f"[startup] Warning: failed to load cohort embeddings ({COHORT_EMB_PATH}): {e}")
            COHORT_EMBS = None

@app.get("/health")
def health():
    return {"ready": EMB_MODEL is not None}

# ---------------------------
# Register endpoint
# ---------------------------
@app.post("/register")
async def register_user(user_id: str = Form(...), images: List[UploadFile] = File(...)):
    """
    Register / save multiple genuine images for a user.
    Form fields:
      - user_id (string)
      - images (list of files)
    """
    if not user_id:
        raise HTTPException(status_code=400, detail="user_id is required")
    if not images or len(images) == 0:
        raise HTTPException(status_code=400, detail="No images uploaded")

    user_dir = os.path.join(DATASET_DIR, user_id)
    genuine_dir = os.path.join(user_dir, "genuine")
    os.makedirs(genuine_dir, exist_ok=True)

    saved_files = []
    for idx, upload in enumerate(images, start=1):
        fname = f"g{int(time.time())}{idx}" + safe_filename(upload.filename)
        out_path = os.path.join(genuine_dir, fname)
        try:
            with open(out_path, "wb") as f:
                contents = await upload.read()
                f.write(contents)
            saved_files.append(out_path)
        except Exception as e:
            # partial failure: continue but warn
            print(f"[register] Failed to save {upload.filename}: {e}")

    return JSONResponse({"status": "ok", "saved": saved_files, "count": len(saved_files)})

# ---------------------------
# List registered users
# ---------------------------
@app.get("/users")
def list_users():
    users = []
    for name in sorted(os.listdir(DATASET_DIR)):
        p = os.path.join(DATASET_DIR, name)
        if os.path.isdir(p):
            users.append(name)
    return {"users": users}

# ---------------------------
# List genuine images (URLs) for a user
# ---------------------------
@app.get("/user/{user_id}/genuine")
def list_user_genuine(user_id: str, request: Request):
    genuine_dir = os.path.join(DATASET_DIR, user_id, "genuine")
    if not os.path.exists(genuine_dir):
        raise HTTPException(status_code=404, detail="User not found or no genuine images")
    files = [f for f in sorted(os.listdir(genuine_dir)) if f.lower().endswith(('.png', '.jpg', '.jpeg'))]
    base = str(request.base_url).rstrip("/")  # e.g., http://localhost:8000
    urls = [f"{base}/uploads/{user_id}/genuine/{f}" for f in files]
    return {"count": len(urls), "images": urls}

# ---------------------------
# Verify endpoint (uses loaded models)
# ---------------------------
@app.post("/verify")
async def verify_endpoint(
    user_id: str = Form(...),
    test_image: UploadFile = File(...),
    tta: bool = Form(True),
    use_pair: bool = Form(False),
    use_cohort: bool = Form(False),
):
    """
    Verify a test image.
    Form fields:
      - user_id (string)
      - test_image (file)
      - tta (bool, default True)        -> enable test-time augmentation
      - use_pair (bool, default False)  -> use pair model ensemble if available
      - use_cohort (bool, default False)-> use cohort z-norm if available
    """
    global EMB_MODEL, PAIR_MODEL, COHORT_EMBS
    if EMB_MODEL is None:
        raise HTTPException(status_code=500, detail="Embedding model not loaded on server")

    genuine_dir = os.path.join(DATASET_DIR, user_id, "genuine")
    if not os.path.exists(genuine_dir):
        raise HTTPException(status_code=404, detail="No such user or no genuine images registered for this user")

    genuines = sorted([os.path.join(genuine_dir, f) for f in os.listdir(genuine_dir)
                       if f.lower().endswith(('.png', '.jpg', '.jpeg'))])
    if len(genuines) < 2:
        return JSONResponse({"status": "error", "detail": "Need at least 2 genuine images registered for this user"}, status_code=400)

    chosen = genuines[:4]  # up to 4 enrollment images

    # Save test image to temp file
    tmp_dir = os.path.join(BASE_DIR, "tmp")
    os.makedirs(tmp_dir, exist_ok=True)
    tmp_name = f"test_{int(time.time())}_" + safe_filename(test_image.filename)
    tmp_path = os.path.join(tmp_dir, tmp_name)
    try:
        with open(tmp_path, "wb") as f:
            f.write(await test_image.read())
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save uploaded test image: {e}")

    # choose optional models/embs
    pair_model_to_use = PAIR_MODEL if use_pair and (PAIR_MODEL is not None) else None
    cohort_embs_to_use = COHORT_EMBS if use_cohort and (COHORT_EMBS is not None) else None

    # run verification in executor (blocking predict calls run here)
    loop = asyncio.get_running_loop()
    try:
        result = await loop.run_in_executor(
            None,
            lambda: verify_with_loaded_model(
                emb_model=EMB_MODEL,
                genuine_paths=chosen,
                test_path=tmp_path,
                scale=0.88,
                global_threshold=None,
                verbose=False,
                tta=tta,
                cohort_embs=cohort_embs_to_use,
                pair_model=pair_model_to_use,
                weight_cosine=0.6,
                pad=8
            )
        )
    except Exception as e:
        # cleanup and propagate error
        try:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
        except Exception:
            pass
        raise HTTPException(status_code=500, detail=f"Verification error: {str(e)}")
    finally:
        # always cleanup tmp file (if not removed earlier)
        try:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
        except Exception:
            pass

    return JSONResponse({"status": "ok", "result": result})

# ---------------------------
# Run helper
# ---------------------------
if __name__ == "_main_":
    # run with: uvicorn server:app --host 0.0.0.0 --port 8000
    uvicorn.run(app, host="0.0.0.0", port=8000)