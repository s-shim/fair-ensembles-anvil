#!/bin/bash
# ReCom (hard VRA: >= 2 majority-Black districts) on Maryland 2012, 8 chains from two very different ARR plans:
# A = simID 607957 (6 Democratic seats, MJN 10,456), B = simID 402224 (7 seats, MJN 17,547); four chains (different seeds) from each: 4 x 2,001 + 4 x 2,000 = 16,004 saved plans after 100 discarded per chain.
# Needs a separate venv ~/recom-env with gerrychain and scipy (do not use arr4m-env).
# Usage (8 cores x up to 5 h):  mkdir -p logs results_recom_md && sbatch -c 8 -t 05:00:00 job_recom_md.slurm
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
for s in 11 12 13 14; do python recom_md_anvil.py $s 2001 100 results_recom_md/recom_md_chain${s}A.csv $A > logs/recom_chain${s}A.log 2>&1 & done
for s in 15 16 17 18; do python recom_md_anvil.py $s 2000 100 results_recom_md/recom_md_chain${s}B.csv $B > logs/recom_chain${s}B.log 2>&1 & done
wait
echo "end $(date)"
