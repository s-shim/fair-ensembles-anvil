# fair-ensembles-anvil

Random districting experiments (Maryland 2012, 8 districts): adaptive randomized rounding with a
population, Voting-Rights-Act and four-partisan-metric penalty in the objective.

* `ARR_Phase1_b_parallel_4m.py` – sampler. Error = population + VRA (>=2 majority-Black districts, 51%) + `METRIC_W` x metric violation
  (EG +-8%, mean-median +-5%, partisan bias = equal seats in a tied election, declination +-30%). A plan is written only when the error is 0.
* `nodes_md_2012_onlyland.csv`, `lines_md_2012_add_onlyland.csv` – input graph (1,809 nodes, 4,730 edges).
* `job_4m.slurm`, `status_4m.py` – Anvil job script and progress report.

## Setup (once, login node)
    git clone -b md-4m https://github.com/<owner>/fair-ensembles-anvil.git && cd fair-ensembles-anvil
    module load python   # python is not on the default PATH on Anvil
    python -m venv ~/arr4m-env && source ~/arr4m-env/bin/activate
    pip install pandas networkx numpy
    mkdir -p logs

## Pilot (16 cores x 2 h = 32 SU)
    sbatch -c 16 -t 02:00:00 --export=ALL,HOURS=2,SIMID0=1000 job_4m.slurm
    squeue -u $USER

## Progress
    cd ~/fair-ensembles-anvil && source ~/arr4m-env/bin/activate && python status_4m.py results_4m

Each job needs a different `SIMID0` (plan ids are SIMID0 + core + cores x iteration).
Plans in progress when the time budget ends are not saved. Do not submit jobs that overlap the Anvil maintenance window (2027-01-08 17:00 to 01-10 21:00 EST).
