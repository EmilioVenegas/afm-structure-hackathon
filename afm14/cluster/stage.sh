#!/bin/bash
# Mirror what the scorer needs onto the Saarland cluster as ~/afm/{afm14,Graph-AFM,hrafm} and write submit files with the remote path.
set -e
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
RH=$(ssh -o BatchMode=yes sic 'echo $HOME'); AFM=$RH/afm
STAGE=/tmp/afm_stage; rm -rf $STAGE; mkdir -p $STAGE/Graph-AFM
rsync -a --exclude __pycache__ $ROOT/Graph-AFM/src $STAGE/Graph-AFM/
rsync -a --exclude __pycache__ --exclude .git $ROOT/Graph-AFM/ProbeParticleModel $STAGE/Graph-AFM/
PP=$STAGE/Graph-AFM/ProbeParticleModel/pyProbeParticle      # the container's numpy is newer than the local 1.23.5
grep -rlE "np\.(int|float|bool|object)\b" $PP --include=*.py | xargs -r sed -i -E 's/np\.(int|float|bool|object)\b/\1/g'
grep -rlE "np\.(Inf|infty|NaN|float_|complex_)\b" $PP --include=*.py | xargs -r sed -i -E 's/np\.(Inf|infty)\b/np.inf/g; s/np\.NaN\b/np.nan/g; s/np\.float_\b/np.float64/g; s/np\.complex_\b/np.complex128/g'
ssh sic "mkdir -p $AFM/afm14/runs $AFM/runlogs"
rsync -a --delete $STAGE/Graph-AFM/ sic:$AFM/Graph-AFM/
rsync -a --exclude runs --exclude __pycache__ $ROOT/afm14/ sic:$AFM/afm14/
[ -f $ROOT/afm14/runs/hard_trials.json ] && rsync -a $ROOT/afm14/runs/hard_trials.json sic:$AFM/afm14/runs/
rsync -a $ROOT/hrafm/ sic:$AFM/hrafm/
for f in setup.sub job.sub; do sed "s#@AFM@#$AFM#g" $ROOT/afm14/cluster/$f.in | ssh sic "cat > $AFM/$f"; done
echo "staged to sic:$AFM"
