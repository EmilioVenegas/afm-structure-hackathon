#!/bin/bash
# Prepare a Colab GPU VM for afm14 jobs. Expects /content/afm_bundle.tgz (Graph-AFM/{ProbeParticleModel,src},
# afm14 code + polyhex library + ood truth molecules) built on the laptop. Run: bash colab_prep.sh
set -e
ROOT=/content/hackaton
mkdir -p $ROOT && tar xzf /content/afm_bundle.tgz -C $ROOT
mkdir -p $ROOT/hrafm $ROOT/afm14/runs
# OpenCL: register the NVIDIA ICD if the loader cannot see it
apt-get -qq install -y ocl-icd-libopencl1 clinfo > /dev/null 2>&1 || true
if ! clinfo -l 2>/dev/null | grep -qi nvidia; then
  mkdir -p /etc/OpenCL/vendors
  LIB=$(ldconfig -p | grep -o '/[^ ]*libnvidia-opencl.so.1' | head -1)
  [ -z "$LIB" ] && LIB=$(find / -name 'libnvidia-opencl.so.1' 2>/dev/null | head -1)
  echo "${LIB:-libnvidia-opencl.so.1}" > /etc/OpenCL/vendors/nvidia.icd
fi
clinfo -l
pip install -q pyopencl
# PPAFM predates numpy 1.24/2.0
PP=$ROOT/Graph-AFM/ProbeParticleModel/pyProbeParticle
grep -rlE "np\.(int|float|bool|object)\b" $PP --include=*.py | xargs -r sed -i -E 's/np\.(int|float|bool|object)\b/\1/g'
grep -rlE "np\.(Inf|infty|NaN|float_|complex_)\b" $PP --include=*.py \
  | xargs -r sed -i -E 's/np\.(Inf|infty)\b/np.inf/g; s/np\.NaN\b/np.nan/g; s/np\.float_\b/np.float64/g; s/np\.complex_\b/np.complex128/g'
sed -i -E 's/\(mol_array := mol\.array\(xyz=True, class_weights=True\)\) != \[\]/len(mol_array := mol.array(xyz=True, class_weights=True)) > 0/' \
  $ROOT/Graph-AFM/src/data_loading.py $ROOT/Graph-AFM/src/models.py
(cd $ROOT/Graph-AFM/src/c && g++ -fPIC -O3 -c matching.cpp && g++ -shared matching.o -o lib.so)
python -c "import pyopencl as cl; print([(p.name, [d.name for d in p.get_devices()]) for p in cl.get_platforms()])"
echo PREP-DONE
