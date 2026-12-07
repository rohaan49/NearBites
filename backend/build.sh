#!/bin/sh
set -eu
mkdir -p .tmp
export TMPDIR="$PWD/.tmp" PIP_NO_CACHE_DIR=1
python3.12 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install 'fastapi>=0.115' 'uvicorn[standard]>=0.30' 'sqlalchemy>=2.0,<3' 'psycopg[binary]>=3.2' 'pydantic[email]>=2.10' 'pwdlib[argon2]>=0.2' 'pyjwt>=2.9' 'alembic>=1.14' 'python-multipart>=0.0.20' 'pillow>=11.0' 'onnxruntime>=1.20' 'numpy>=2' 'cloudinary>=1.44,<2'
# The ONNX model is too big for Shiplane's 10 MB upload, so fetch it from the repo (main, else the deploy branch).
mkdir -p models
for REF in main shiplane-deploy-fixes; do
  curl -fsSL --retry 3 -o models/chefcam-gloves-hairnet.onnx "https://github.com/rohaan49/NearBites/raw/$REF/backend/models/chefcam-gloves-hairnet.onnx" && break
done > model-download.log 2>&1 || echo "model download failed; ChefCam check unavailable" >> model-download.log
ls -la models >> model-download.log 2>&1
echo build-ok
rm -rf .tmp
