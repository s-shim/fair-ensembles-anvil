#!/bin/bash
# ReCom on Maryland 2012 with TWO hard constraints at every step: >= 2 majority-Black districts AND all four partisan-fairness criteria.
# 8 chains from two different plans that satisfy both (from the ARR run that imposes the criteria, results_4m):
# A = simID 1000 (7 Democratic seats), B = simID 1002 (6 Democratic seats); four chains from each, 1,000 saved plans each (every 100th step) after 50 discarded.
# Needs ~/recom-env (gerrychain + scipy). Usage (8 cores x up to 5 h = at most 40 SU):  mkdir -p logs results_recom_c4 && sbatch -c 8 -t 05:00:00 job_recom_c4.slurm
#SBATCH -A mth260052
#SBATCH -p shared
#SBATCH -N 1
#SBATCH -n 1
#SBATCH --mem-per-cpu=2G
#SBATCH -J recomc4
#SBATCH -o logs/%x_%j.out
#SBATCH -e logs/%x_%j.err

module purge
module load ${PYMODULE:-python}
unset PYTHONPATH PYTHONHOME
source ${RECOM_ENV:-~/recom-env}/bin/activate
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
cd "${SLURM_SUBMIT_DIR:-$PWD}"
mkdir -p results_recom_c4
echo "start $(date) host $(hostname)"
A=results_4m/solution/randomPlan_MD2010_4m_1000.csv
B=results_4m/solution/randomPlan_MD2010_4m_1002.csv
for f in $A $B; do [ -f $f ] || { echo "missing $f"; exit 1; }; done
for s in 31 32 33 34; do python recom_md_c4.py $s 1000 50 results_recom_c4/c4_chain${s}A.csv $A > logs/c4_chain${s}A.log 2>&1 & done
for s in 35 36 37 38; do python recom_md_c4.py $s 1000 50 results_recom_c4/c4_chain${s}B.csv $B > logs/c4_chain${s}B.log 2>&1 & done
wait
echo "end $(date)"
