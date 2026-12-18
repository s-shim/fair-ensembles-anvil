import pandas as pd
import networkx as nx
import random
import math
from itertools import product
import copy
import datetime
import time
import multiprocessing as mp
import os


# define functions
def gerrymanderScore(districtG):
    node_sums = {
        source: sum(lengths.values()) 
        for source, lengths in nx.all_pairs_shortest_path_length(districtG)
    }
    
    # Pick the node with the minimum sum
    best_node = min(node_sums, key=node_sums.get)
    min_sum = node_sums[best_node]

    return min_sum, best_node


def PTBX(seed,numDistricts,G):
    ptbX = {}
    for u in G.nodes():
        for g in range(numDistricts):
            ptbX[u,g] = seed[u,g] * random.random()
            #ptbX[u,g] = halfX[u,g] + (1 - halfX[u,g]) * random.random()
    return ptbX


def RMSD_Evaluate(seed,numDistricts,nodeList):     
    RMSD = 0.0
    for u in nodeList:
        for j in range(numDistricts):
            RMSD += (seed[u,j] - 0.5) ** 2
    RMSD = RMSD / (len(nodeList) * numDistricts)
    RMSD = math.sqrt(RMSD)
    return RMSD


def EQERROR(district,population,b_population,min_pop,max_pop,numDistricts):
    totalError = 0
    pop_district = {}
    b_pop_district = {}
    for i in range(numDistricts):
        population_i = 0
        pop_district[i] = 0
        b_pop_district[i] = 0
        for u in district[i]:
            population_i += population[u]
            pop_district[i] += population[u]
            b_pop_district[i] += b_population[u]
        lower_error = min_pop - population_i
        upper_error = population_i - max_pop
        totalError += max(0,lower_error,upper_error)
    return totalError, pop_district, b_pop_district


print(datetime.datetime.now(),'START')

# input data and parameters
lines = pd.read_csv('lines_md_2012_add_onlyland.csv')
nodes = pd.read_csv('nodes_md_2012_onlyland.csv')
planID = 'CD'
census = pd.read_csv('nodes_md_2012_onlyland.csv') # ADJ_POPULA precinct2010
tol = 0.05
districtIDList = sorted(list(set(nodes[planID])))
numDistricts = len(districtIDList)
nodeList = list(nodes['NAME'])
lineList = list(lines['Line'])
prodList = list(product(nodeList, range(len(districtIDList))))
simID = int(os.environ.get('SIMID0','1000'))
num_majority_black = 2
majority_percent = 0.51


done0 = {}
for u in nodeList:
    done0[u] = -1

nextPairFunction0 = {}
for (u,j) in prodList:
    nextPairFunction0[u,j] = 0

# construct adjacency graph and profile census data
population = {}
b_population = {}

G = nx.Graph()

pop_sum = 0
for v in nodeList:    
    G.add_node(v)  
    
    [districtID_v] = nodes.loc[nodes['NAME']==v,planID]

    [population_v] = census.loc[census['NAME']==v,'ADJ_POP']
    population[v] = population_v
    pop_sum += population_v    

    [b_population_v] = census.loc[census['NAME']==v,'ADJ_BLACK']
    b_population[v] = b_population_v
    
avg_pop = pop_sum / len(districtIDList)
min_pop = avg_pop * (1 - tol)
max_pop = avg_pop * (1 + tol)
    
for l in lineList:
    [Source_l] = lines.loc[lines['Line']==l,'Source']
    [Target_l] = lines.loc[lines['Line']==l,'Target']

    G.add_edge(Source_l,Target_l)

neighborsOf = {}
for v in nodeList:
    neighborsOf[v] = list(G.neighbors(v))


# ---- four-metric penalty (added) -------------------------------------------------
# Signed metrics, positive = favours Democrats; limits as in the paper:
# EG +-8%, MM +-5%, partisan bias: equal seats (n/2) in a tied statewide election, Declination +-30%.
METRIC_W = float(os.environ.get('METRIC_W','20000'))   # penalty (in persons) per unit of normalised violation
LIM_EG, LIM_MM, LIM_DE = 0.08, 0.05, 0.30
voteD = dict(zip(nodes['NAME'], nodes['USH12D']))
voteR = dict(zip(nodes['NAME'], nodes['USH12R']))
def four_metrics_raw(district, numDistricts):
    d = [sum(voteD[u] for u in district[g]) for g in range(numDistricts)]
    r = [sum(voteR[u] for u in district[g]) for g in range(numDistricts)]
    t = [d[g] + r[g] for g in range(numDistricts)]
    s = [d[g] / t[g] for g in range(numDistricts)]
    T = sum(t)
    wd = sum((d[g] - t[g] / 2) if d[g] > r[g] else d[g] for g in range(numDistricts))
    wr = sum((r[g] - t[g] / 2) if r[g] > d[g] else r[g] for g in range(numDistricts))
    eg = (wr - wd) / T
    srt = sorted(s)
    med = (srt[numDistricts // 2 - 1] + srt[numDistricts // 2]) / 2 if numDistricts % 2 == 0 else srt[numDistricts // 2]
    mm = med - sum(s) / numDistricts
    share = sum(d) / T
    pbseats = sum(1 for g in range(numDistricts) if s[g] + 0.5 - share > 0.5)
    W_ = [g for g in range(numDistricts) if s[g] > 0.5]
    L_ = [g for g in range(numDistricts) if s[g] <= 0.5]
    if len(L_) == 0:
        de = -1.0
    elif len(W_) == 0:
        de = 1.0
    else:
        fw, fl = len(W_) / numDistricts, len(L_) / numDistricts
        mw = sum(s[g] for g in W_) / len(W_)
        ml = sum(s[g] for g in L_) / len(L_)
        de = 2 / math.pi * (math.atan((1 - 2 * ml) / fl) - math.atan((2 * mw - 1) / fw))
    return eg, mm, pbseats, de, len(W_)
def metric_violation(district, numDistricts):
    # a rounding step can leave a district empty (no votes): the metrics are undefined there, so charge a fixed large violation
    if any(sum(voteD[u] + voteR[u] for u in district[g]) <= 0 for g in range(numDistricts)):
        return 10.0
    eg, mm, pbseats, de, nw = four_metrics_raw(district, numDistricts)
    return (max(0, abs(eg) - LIM_EG) / LIM_EG + max(0, abs(mm) - LIM_MM) / LIM_MM
            + abs(pbseats - numDistricts / 2) + max(0, abs(de) - LIM_DE) / LIM_DE)
def metric_penalty(district, numDistricts):
    return METRIC_W * metric_violation(district, numDistricts)
MAX_SECONDS = float(os.environ.get('MAX_SECONDS','1e18'))
NITER = int(os.environ.get('NITER','150'))
OUT = os.environ.get('OUTDIR','result1b_4m')
GT0 = time.time()
# -----------------------------------------------------------------------------------

numCores = 8
core = 0
parameters = simID,majority_percent, num_majority_black, prodList, numDistricts
inputPackage = neighborsOf, G, nodeList, min_pop, max_pop, b_population, population, nextPairFunction0, done0    

def main(core, numCores, parameters,inputPackage):

    initialSimID,majority_percent, num_majority_black, prodList, numDistricts = parameters
    neighborsOf, G, nodeList, min_pop, max_pop, b_population, population, nextPairFunction0, done0 = inputPackage    
    
    def ptbXkey(e):
        (u,g) = e
        return ptbX[u,g]
    
    
    def Rounding(nextPairFunction0,numDistricts,district,neighborsOf,done):    
        # next units
        nextPairFunction = copy.deepcopy(nextPairFunction0)
        nextPairs = set()
        nextNodes = []
        for j in range(numDistricts):
            for u in district[j]:
                for v in neighborsOf[u]:
                    if done[v] == 0:
                        nextPairs.add((v,j))
                        nextPairFunction[v,j] = 1
                    if done[v] == -1:
                        done[v] = 0
                        nextNodes += [v]
                        nextPairs.add((v,j))
                        nextPairFunction[v,j] = 1
        
        while len(nextPairs) > 0:
            (node_maxPair, district_maxPair) = max(nextPairs,key=ptbXkey)
            district[district_maxPair] += [node_maxPair]
            done[node_maxPair] = 1
            nextNodes.remove(node_maxPair) 
            for j in range(numDistricts):
                if nextPairFunction[node_maxPair,j] == 1:
                    nextPairFunction[node_maxPair,j] = 0 
                    nextPairs.remove((node_maxPair,j))
                
            for v in neighborsOf[node_maxPair]:
                if done[v] == 0:
                    nextPairs.add((v,district_maxPair))
                    nextPairFunction[v,district_maxPair] = 1
                if done[v] == -1:
                    done[v] = 0 
                    nextNodes.append(v)
                    nextPairs.add((v,district_maxPair))
                    nextPairFunction[v,district_maxPair] = 1
        
        return district
    
    
    def b_error2(j):
        return b_error[j]

    
    for iteration in range(NITER):
        simID = initialSimID + core + numCores * iteration
        tic = time.time()
    
        # define centroid
        halfX = {}    
        for u in nodeList:
            for j in range(numDistricts):
                halfX[u,j] = 0.5
        
        seed = copy.deepcopy(halfX)
        RMSD = RMSD_Evaluate(seed,numDistricts,nodeList)
        
        
        ptbX = PTBX(seed,numDistricts,G)
        
        # initial none-mpty districts 
        sortList = sorted(prodList, key=ptbXkey, reverse=True)
        district = {}
        doneNodes = []
        done = copy.deepcopy(done0)
        for j in range(numDistricts):
            district[j] = []
        for j in range(numDistricts):
            if len(district[j]) == 0:
                for (u,k) in sortList:
                    if k == j:
                        district[j] += [u]
                        done[u] = 1
                        doneNodes += [u]
                        break
        
        district = Rounding(nextPairFunction0,numDistricts,district,neighborsOf,done)
        
        totalError, pop_district, b_pop_district = EQERROR(district,population,b_population,min_pop,max_pop,numDistricts)
        b_error = {}
        for j in range(numDistricts):
            b_error[j] = pop_district[j] - (1 / majority_percent) * b_pop_district[j]   
        b_list = sorted(list(range(numDistricts)),key=b_error2)
        for j in range(num_majority_black):
            totalError += max(0,b_error[b_list[j]])
        totalError += metric_penalty(district,numDistricts)
        
        bestDistrict = copy.deepcopy(district)
        bestTrial = 0
        bestError = totalError    
        trial = 0

        coreArray  = [core]
        trialArray = [bestTrial]
        errorArray = [bestError]
        toc = time.time()
        timeArray = [toc - tic]
        
        totalTrials = 1000000
        seed = copy.deepcopy(halfX)
        nLocal = 0
        move = True
        for trial in range(1,totalTrials):
            if trial % 200 == 0 and time.time() - GT0 > MAX_SECONDS:
                return
            ptbX = PTBX(seed,numDistricts,G)    
            RMSD = RMSD_Evaluate(seed,numDistricts,nodeList)
            
            # initial none-mpty districts 
            sortList = sorted(prodList, key=ptbXkey, reverse=True)
            district = {}
            doneNodes = []
            done = copy.deepcopy(done0)
            for j in range(numDistricts):
                district[j] = []
            for j in range(numDistricts):
                if len(district[j]) == 0:
                    for (u,k) in sortList:
                        if k == j:
                            district[j] += [u]
                            done[u] = 1
                            doneNodes += [u]
                            break   
            district = Rounding(nextPairFunction0,numDistricts,district,neighborsOf,done)   
            totalError, pop_district, b_pop_district = EQERROR(district,population,b_population,min_pop,max_pop,numDistricts)
            b_error = {}
            for j in range(numDistricts):
                b_error[j] = pop_district[j] - (1 / majority_percent) * b_pop_district[j]   
            b_list = sorted(list(range(numDistricts)),key=b_error2)
            for j in range(num_majority_black):
                totalError += max(0,b_error[b_list[j]])
            totalError += metric_penalty(district,numDistricts)
            
            same = True
            for g in range(numDistricts):
                if same == False:
                    break
                for u in bestDistrict[g]:
                    if u not in district[g]:
                        same = False
                        break
            if same == True:
                nLocal += 1
                move = True
                if random.random() < min(1, nLocal/20) * RMSD:
                    seed = copy.deepcopy(halfX)
                    nLocal = 0
                    move = False
            else:
                nLocal = 0
                move = True
                if bestError > totalError:
                    bestError = totalError
                    bestTrial = trial
                    bestDistrict = copy.deepcopy(district)
                    toc = time.time()

                    coreArray += [core]
                    trialArray += [bestTrial]
                    errorArray += [bestError]
                    timeArray += [toc - tic]
                    processTable = pd.DataFrame(list(zip(coreArray,trialArray,errorArray,timeArray)),columns =['Core','Trial','Error','Time'])
                    processTable.to_csv(OUT+'/process/process_4m_%s.csv'%simID, index = False)#Check

                    if bestError < 0.0001:
                        b_district = {}
                        for j in range(numDistricts):
                            b_district[j] = 0
                        for j in range(num_majority_black):
                            b_district[b_list[j]] = 1
        
                        districtInverse = {}
                        simList = []
                        gsList = []
                        lenList = []
                        avgScore = {}
                        connList = []
                        vraList = []
                        for g in range(numDistricts):
                            vraList += [b_district[g]]
                            simList += [simID]
                            districtG = G.subgraph(bestDistrict[g])
                            connList += [nx.is_connected(districtG)]
                            gs, cen = gerrymanderScore(districtG)
                            gsList += [gs]
                            lenList += [len(bestDistrict[g])]
                            for u in bestDistrict[g]:
                                districtInverse[u] = g
                                avgScore[u] = gs / len(bestDistrict[g])
                        gsTable = pd.DataFrame(list(zip(simList,list(range(numDistricts)),vraList,connList,lenList,gsList)),columns =['Simulation','District','Black','Connected', 'Size','Gerry Score'])
                        gsTable.to_csv(OUT+'/report/gerryscore_4m_%s.csv'%simID, index = False)#Check
                                
                        districtArray = []
                        avgList = []
                        vraDList = []
                        for v in nodeList:                    
                            vraDList += [b_district[districtInverse[v]]]
                            districtArray += [districtInverse[v]]
                            avgList += [avgScore[v]]
                        feasSolution = pd.DataFrame(list(zip(nodeList,districtArray,vraDList,avgList)),columns =['Node','District','Black','avgScore'])
                        feasSolution.to_csv(OUT+'/solution/randomPlan_MD2010_4m_%s.csv'%simID, index = False)#Check
                        print('FEASIBLE core',core,'simID',simID,'trial',bestTrial,'EG,MM,PBseats,DE,Dseats =',[round(x,4) for x in four_metrics_raw(bestDistrict,numDistricts)],flush=True)
                                       
                        break
        
        
            if move == True:
                alpha = 1 / (1 + math.exp(4 * RMSD))
                for g in range(numDistricts):
                    for u in G.nodes():
                        seed[u,g] = (1 - alpha) * seed[u,g]
        
                for g in range(numDistricts):
                    for u in bestDistrict[g]:
                        seed[u,g] += alpha * 1
        

def main2(arg):
    core, numCores, parameters,inputPackage = arg
    try:
        return main(core, numCores, parameters,inputPackage)
    except Exception:
        import traceback
        print('CORE FAILED', core, traceback.format_exc(), flush=True)  # one failing core must not stop the others
        return None


if __name__ == '__main__':
    numCores = int(os.environ.get('NCORES', len(os.sched_getaffinity(0))))  # cores actually allocated by Slurm
    p = mp.Pool(numCores)

    multiArgs = []  
    for core in range(numCores):
        multiArgs += [(core, numCores, parameters, inputPackage)]  

    results = p.map(main2, multiArgs)
    
    
    
    
    
