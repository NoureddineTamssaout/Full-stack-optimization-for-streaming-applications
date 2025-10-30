#-----------------------------------------------------------------------------
# Copyright 2025 IFPEN (www.ifpenergiesnouvelles.com) Inria (inria.fr)
# See the top-level LICENSE file for details.
#-----------------------------------------------------------------------------

import pandas as pd
import seaborn as sb
import numpy as np
import matplotlib.pyplot as plt
import argparse
import re
import numpy as np
import corhpex

database = "example.db"
app = "cp-bench_cp_rand"
corhpex.use_db(database)
raw_metrics = corhpex.get_app_metrics(app)

metrics = [[m, np.median(raw_metrics[m]["rdtsc"]),np.median(raw_metrics[m]["energy"])] for m in raw_metrics]
data = pd.DataFrame(metrics, columns=['configs', 'time', 'energy'])

time_mean = np.mean(data['time'])
data['Speedup'] = np.full(data['time'].shape, time_mean)/data['time']

energy_mean = np.mean(data['energy'])
data['Energy_savings'] = np.full(data['energy'].shape, energy_mean)/data['energy']

data['threads'] = data['configs'].str.extractall(r'th(\d+)').unstack().fillna('').sum(axis=1).astype(int)
data['pkg_bit'] = data['configs'].str.extractall(r'pkg(\d+)').unstack().fillna('').sum(axis=1).astype(int)
data['die_bit'] = data['configs'].str.extractall(r'die(\d+)').unstack().fillna('').sum(axis=1).astype(int)
data['l3_bit'] = data['configs'].str.extractall(r'l3(\d+)').unstack().fillna('').sum(axis=1).astype(int)
data['smt_bit'] = data['configs'].str.extractall(r'smt(\d+)').unstack().fillna('').sum(axis=1).astype(int)
data['scatter_factor'] = (1-data['pkg_bit'])*4 + (1-data['die_bit'])*2 + (1-data['l3_bit'])


# Plot 
f, axs = plt.subplots(figsize=(8, 4), layout="tight")
sb.scatterplot(data_, y="Energy_savings", x="Speedup", hue="threads", size="scatter_factor", palette="muted", alpha=0.3, sizes=(20, 200), ax=axs)
f.savefig("time_energy_cp.png")

# Print the pareto set
def pareto2d(points):
    pareto = []
    points = points.sort_values(["time", "energy"], ascending=[True, True])
    for p in points.itertuples():
        x, y = p.time, p.energy
        if pareto == [] or y < pareto[-1].energy :
            pareto.append(p)
    return pareto

pareto = pd.DataFrame(pareto2d(data_))
print(pareto["configs"])
