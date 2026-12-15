#!/bin/bash
# Colab setup: reproduces the local layout   <root>/{afm14,Graph-AFM,hrafm}
# Usage (in Colab):  !bash /content/afm-repo/colab_setup.sh
# Expects the real data zip at /content/download.zip (upload it via the Files pane).
set -e
ROOT=/content/hackaton
REPO=$(cd "$(dirname "$0")" && pwd)
mkdir -p $ROOT && cd $ROOT
rm -rf afm14 && cp -r $REPO/afm14 afm14

if [ ! -d Graph-AFM ]; then
  git clone -q https://github.com/SINGROUP/Graph-AFM.git
  (cd Graph-AFM && git clone -q https://github.com/ProkopHapala/ProbeParticleModel.git \
     && cd ProbeParticleModel && git checkout -q 99c152328808989f7a1f6206159b0d28cb03c17a)
  # CPU peak finding (no nvcc, and a site-packages `cuda` package shadows src/cuda)
  (cd Graph-AFM && git apply $REPO/patches/graph_afm_cpu_peaks.patch)
  # PPAFM predates numpy 1.24/2.0: np.int, np.float, np.Inf ... were removed
  PP=Graph-AFM/ProbeParticleModel/pyProbeParticle
  grep -rlE "np\.(int|float|bool|object)\b" $PP --include=*.py | xargs -r sed -i -E 's/np\.(int|float|bool|object)\b/\1/g'
  grep -rlE "np\.(Inf|infty|NaN|float_|complex_)\b" $PP --include=*.py \
    | xargs -r sed -i -E 's/np\.(Inf|infty)\b/np.inf/g; s/np\.NaN\b/np.nan/g; s/np\.float_\b/np.float64/g; s/np\.complex_\b/np.complex128/g'
  (cd Graph-AFM && bash build.sh)
fi

pip install -q pyopencl scikit-image h5py imageio
# OpenCL: expose the NVIDIA ICD if the driver ships it; pocl (CPU) stays as a slow fallback
apt-get install -qq -y ocl-icd-libopencl1 clinfo pocl-opencl-icd > /dev/null
mkdir -p /etc/OpenCL/vendors
if ldconfig -p | grep -q libnvidia-opencl; then echo libnvidia-opencl.so.1 > /etc/OpenCL/vendors/nvidia.icd; fi
python - <<'EOF'
import pyopencl as cl
for p in cl.get_platforms():
    print('OpenCL platform:', p.name, [d.name for d in p.get_devices()])
EOF

[ -f /content/download.zip ] && mkdir -p hrafm && unzip -qo /content/download.zip -d hrafm
cd Graph-AFM/scripts
python -c "
import sys; sys.path.append('../src')
from utils import download_molecules
download_molecules('./Molecules', verbose=1)"
echo SETUP-DONE
