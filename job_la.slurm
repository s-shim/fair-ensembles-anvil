#!/bin/bash
# Louisiana RG-ARR+VRA (no four metrics). Usage (example, 16 cores x 4 h = 64 SU):
#   sbatch -c 16 -t 04:00:00 --export=ALL,HOURS=4,SIMID0=1000 job_la.slurm
# (old header follows)
# Usage (pilot, 16 cores x 2 h = 32 SU):
#   mkdir -p logs results_la/process results_la/report results_la/solution
#   sbatch -c 16 -t 02:00:00 --export=ALL,HOURS=2,SIMID0=1000 job_4m.slurm
# Production (example, 64 cores x 48 h = 3,072 SU; use a different SIMID0 for every job):
#   sbatch -c 64 -t 48:00:00 --export=ALL,HOURS=48,SIMID0=100000 job_4m.slurm
# Black-share requirement of the two majority-Black districts: MAJ=0.500001 (default, i.e. > 0.5)
# Optional: PBSMOOTH=1 (default; continuous partisan-bias penalty, 0 = integer), METRIC_W=20000 (penalty per unit of normalised metric violation), NITER=150 (plans per core)
#SBATCH -A mth260052
#SBATCH -p shared
#SBATCH -N 1
#SBATCH -n 1
#SBATCH --mem-per-cpu=2G
#SBATCH -J arrla
#SBATCH -o logs/%x_%j.out
#SBATCH -e logs/%x_%j.err

module purge
module load ${PYMODULE:-python}   # Anvil: the venv's python comes from this module (set PYMODULE=python/<version> to pin)
unset PYTHONPATH PYTHONHOME
source ~/arr4m-env/bin/activate
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1

cd "${SLURM_SUBMIT_DIR:-$PWD}"
HOURS=${HOURS:-2}
# program-internal time budget: 30 minutes shorter than the Slurm limit
export MAX_SECONDS=$(( HOURS * 3600 - 1800 ))
export NCORES=${SLURM_CPUS_PER_TASK:-1}
export SIMID0=${SIMID0:-1000}
export OUTDIR=${OUTDIR:-results_la}
mkdir -p "$OUTDIR/process" "$OUTDIR/report" "$OUTDIR/solution"

echo "python $(which python) $(python --version 2>&1)"
echo "start $(date) host $(hostname) cores $NCORES max_seconds $MAX_SECONDS simid0 $SIMID0 metric_w ${METRIC_W:-20000} maj ${MAJ:-0.500001} outdir $OUTDIR"
python ARR_fast_la.py
echo "end $(date)"
