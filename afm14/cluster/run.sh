#!/bin/bash
# Generic job wrapper: python <args> inside afm14 with the venv and the NVIDIA OpenCL ICD.
cd $AFM/afm14
. $AFM/venv/bin/activate
export OCL_ICD_VENDORS=$AFM/OpenCL/vendors
exec python "$@"
