#!/bin/bash
# One-off (runs inside the container): venv on /home reusing the image's torch, pyopencl + NVIDIA ICD, diagnostics.
set -e
cd $AFM
python3 -m venv --system-site-packages venv
. venv/bin/activate
pip install -q --no-cache-dir pyopencl scipy scikit-image matplotlib pillow
mkdir -p OpenCL/vendors && echo libnvidia-opencl.so.1 > OpenCL/vendors/nvidia.icd
export OCL_ICD_VENDORS=$AFM/OpenCL/vendors
python - <<'PY'
import numpy, scipy, torch, pyopencl as cl
print('numpy', numpy.__version__, 'scipy', scipy.__version__, 'torch', torch.__version__, 'cuda', torch.cuda.is_available())
for p in cl.get_platforms(): print('OpenCL:', p.name, [d.name for d in p.get_devices()])
PY
