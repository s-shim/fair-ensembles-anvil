#!/bin/bash
# ReCom (hard VRA: >= 2 majority-Black districts) on Maryland 2012, 4 independent chains from the enacted plan.
# Each chain: 100 saved plans discarded, then 4,001 saved plans (every 100th step) -> 16,004 plans in total; MJN and the four metrics per plan.
# Usage (4 cores x up to 4 h):  mkdir -p logs results_recom_md && sbatch -c 4 -t 04:00:00 job_recom_md.slurm
#SBATCH -A mth260052
#SBATCH -p shared
#SBATCH -N 1
#SBATCH -n 1
#SBATCH --mem-per-cpu=2G
#SBATCH -J recommd
#SBATCH -o logs/%x_%j.out
#SBATCH -e logs/%x_%j.err

module purge
module load ${PYMODULE:-python}
unset PYTHONPATH PYTHONHOME
source ~/arr4m-env/bin/activate
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
cd "${SLURM_SUBMIT_DIR:-$PWD}"
mkdir -p results_recom_md
echo "start $(date) host $(hostname)"
for s in 11 12 13 14; do
  python recom_md_anvil.py $s 4001 100 results_recom_md/recom_md_chain$s.csv > logs/recom_chain$s.log 2>&1 &
done
wait
echo "end $(date)"
