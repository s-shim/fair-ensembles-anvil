#!/bin/bash
# ReCom (hard VRA: >= 2 majority-Black districts) on Maryland 2012, 4 chains from two very different ARR plans:
# A = simID 607957 (6 Democratic seats, MJN 10,456), B = simID 402224 (7 seats, MJN 17,547); two chains (different seeds) from each.
# Each chain: 100 saved plans discarded, then 4,001 saved plans (every 100th step) -> 16,004 plans in total; MJN and the four metrics per plan.
# Needs a separate venv ~/recom-env with gerrychain and scipy (do not use arr4m-env).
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
source ${RECOM_ENV:-~/recom-env}/bin/activate
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
cd "${SLURM_SUBMIT_DIR:-$PWD}"
mkdir -p results_recom_md
echo "start $(date) host $(hostname)"
A=results_md_rg3/solution/randomPlan_MD2010_4m_607957.csv
B=results_md_rg2/solution/randomPlan_MD2010_4m_402224.csv
for f in $A $B; do [ -f $f ] || { echo "missing $f"; exit 1; }; done
python recom_md_anvil.py 11 4001 100 results_recom_md/recom_md_chain11A.csv $A > logs/recom_chain11A.log 2>&1 &
python recom_md_anvil.py 12 4001 100 results_recom_md/recom_md_chain12A.csv $A > logs/recom_chain12A.log 2>&1 &
python recom_md_anvil.py 13 4001 100 results_recom_md/recom_md_chain13B.csv $B > logs/recom_chain13B.log 2>&1 &
python recom_md_anvil.py 14 4001 100 results_recom_md/recom_md_chain14B.csv $B > logs/recom_chain14B.log 2>&1 &
wait
echo "end $(date)"
