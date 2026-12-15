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

# numpy 2: `ndarray != []` now raises instead of returning a bool (idempotent, runs on every setup)
sed -i -E 's/\(mol_array := mol\.array\(xyz=True, class_weights=True\)\) != \[\]/len(mol_array := mol.array(xyz=True, class_weights=True)) > 0/' \
  Graph-AFM/src/data_loading.py Graph-AFM/src/models.py

pip install -q pyopencl scikit-image h5py imageio
# OpenCL: Colab GPU runtimes already expose the 'NVIDIA CUDA' platform; no apt packages needed
python - <<'EOF'
import pyopencl as cl
for p in cl.get_platforms():
    print('OpenCL platform:', p.name, [d.name for d in p.get_devices()])
EOF

if [ -f /content/download.zip ]; then mkdir -p hrafm && unzip -qo /content/download.zip -d hrafm; else echo "WARNING: /content/download.zip missing (real data not unpacked)"; fi
cd Graph-AFM/scripts
python -c "
import sys; sys.path.append('../src')
from utils import download_molecules
download_molecules('./Molecules', verbose=1)"
echo SETUP-DONE
