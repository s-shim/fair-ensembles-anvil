import glob, pandas as pd
fs = sorted(glob.glob('results_recom_md/recom_md_chain*.csv'))
d = pd.concat([pd.read_csv(f).assign(chain=f.split('chain')[1].split('.')[0]) for f in fs], ignore_index=True)
d.to_csv('results_recom_md_summary.csv', index=False)
print(len(d), 'plans;', 'Pass4', int(d.Pass4.sum()), '(%.1f%%)' % (100 * d.Pass4.mean()), '; nMB>=2 for all:', bool((d.nMB >= 2).all()), '; max pop dev %.4f' % d.maxPopDev.max())
print(d.groupby('chain').agg(n=('MJN', 'size'), MJN=('MJN', 'mean'), cut=('cut', 'mean'), seats7=('DemSeats', lambda s: (s == 7).mean()), Pass4=('Pass4', 'mean')).round(3))
print('wrote results_recom_md_summary.csv')
