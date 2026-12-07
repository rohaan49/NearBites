#!/bin/sh
set -eu
mkdir -p .tmp
export TMPDIR="$PWD/.tmp" PIP_NO_CACHE_DIR=1
python3.12 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install --index-url https://download.pytorch.org/whl/cpu torch torchvision
.venv/bin/pip install 'fastapi>=0.115' 'uvicorn[standard]>=0.30' 'sqlalchemy>=2.0,<3' 'psycopg[binary]>=3.2' 'pydantic[email]>=2.10' 'pwdlib[argon2]>=0.2' 'pyjwt>=2.9' 'alembic>=1.14' 'python-multipart>=0.0.20' 'pillow>=11.0' 'ultralytics==8.4.164' 'cloudinary>=1.44,<2'
mkdir -p models
URL=https://media.githubusercontent.com/media/rohaan49/NearBites/main/backend/models/chefcam-gloves-hairnet.pt
RAW=https://github.com/rohaan49/NearBites/raw/main/backend/models/chefcam-gloves-hairnet.pt
( curl -fsSL --retry 3 -o models/chefcam-gloves-hairnet.pt "$RAW" \
  || .venv/bin/python -c "import urllib.request as u; u.urlretrieve('$RAW', 'models/chefcam-gloves-hairnet.pt')" \
  || curl -fsSL --retry 3 -o models/chefcam-gloves-hairnet.pt "$URL" ) > model-download.log 2>&1 \
  || echo "model download failed; ChefCam check unavailable" >> model-download.log
ls -la models >> model-download.log 2>&1
echo build-ok
rm -rf .tmp
