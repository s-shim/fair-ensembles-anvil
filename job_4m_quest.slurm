#!/bin/bash
# Maryland RG-ARR+VRA, no metric penalty on Northwestern Quest (account p53049, partition normal).
# Usage (example, 28 cores x 24 h):
#   mkdir -p logs && sbatch -c 28 -t 24:00:00 --export=ALL,HOURS=24,SIMID0=500000,OUTDIR=results_md_Q1,METRIC_W=0,NITER=400 job_4m_quest.slurm
# One run = NCORES processes (one per core), each makes up to NITER (default 150) plans; use a different SIMID0 and OUTDIR for every job.
# Quest has an old python (3.7): if networkx is missing run once on the login node:  module load anaconda3; pip install --user "networkx<2.7"
#SBATCH -A p53049
#SBATCH -p normal
#SBATCH -N 1
#SBATCH -n 1
#SBATCH --mem-per-cpu=2G
#SBATCH -J MD_ARR
#SBATCH -o logs/%x_%j.out
#SBATCH -e logs/%x_%j.err

module purge
module load anaconda3
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1

cd "${SLURM_SUBMIT_DIR:-$PWD}"
HOURS=${HOURS:-24}
export MAX_SECONDS=$(( HOURS * 3600 - 1800 ))    # 30 minutes shorter than the Slurm limit
export NCORES=${SLURM_CPUS_PER_TASK:-1}
export SIMID0=${SIMID0:-500000}
export MAJ=${MAJ:-0.500001} METRIC_W=${METRIC_W:-0}
export OUTDIR=${OUTDIR:-results_md_Q}
mkdir -p "$OUTDIR/process" "$OUTDIR/report" "$OUTDIR/solution"

echo "python $(which python) $(python --version 2>&1)"
echo "start $(date) host $(hostname) cores $NCORES max_seconds $MAX_SECONDS simid0 $SIMID0 outdir $OUTDIR"
python ARR_fast_4m.py
echo "end $(date)"
