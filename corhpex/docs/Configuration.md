<!--
-----------------------------------------------------------------------------
 Copyright 2025 IFPEN (www.ifpenergiesnouvelles.com) Inria (inria.fr)
 See the top-level LICENSE file for details.
-----------------------------------------------------------------------------
-->
# Configuration

Experiments are configured in toml files. For more information, checkout [TOML's official specs](https://toml.io).

## Experiment

At the top level of the file, you parametrize the experiment with the following fields:

:name: *(mendatory)* The name of the experiment as it will be stored in the database
:meta_rep: *(mendatory)* The number of meta-repetitions to execute
:stat_fn: *(mendatory, to be removed)* The list of statistics to compute on meta-repetitions. Only "med" for median and "mean" are supported.
:algo: *(optional)* The algorithm to use (see <project:#exploration-algorithms>)

```{code-block} toml
:caption: Example of experiment
name = "my_xp"
meta_rep = 1
stat_fn = ["med", "mean"]
```

## Benchmarks and applications

A benchmark is declared in an array of tables with the following fields:
:id: *(mendatory)* The benchmark identifier
:root_dir: *(mendatory)* The path to the root directory of the benchmark
:compile_cmd: *(optional)* The compilation command. It should finish in the same directory where it started. This command will be executed from the root directory. It may contain the `<compiler_flags>` placeholder that will be replaced by compiler flags from the optimization space.

```{code-block} toml
:caption: Example of benchmark
[[benchmarks]]
id = "my-bench"
root_dir = "my-bench"
compile_cmd = "mkdir build; cd build; cmake ..; make; cd -"
```

Applications are declared after each benchmark in an other array of tables with the following fields:
:id: *(mendatory)* The identifier of the application
:root_dir: *(mendatory)* The path to the root directory of the application from the benchmark directory
:compile_cmd: *(mendatory if none was provided by at the benchmark level)* See benchmarks `compiled_cmd`.
:exec_cmd: *(mendatory)* The execution command. It will be launched from the application's root directory. I may contain 2  placeholders: `<exec_flags>` which will be replaced by execution flags from the exploration space and `<variants>` which will be replaced by variants of the application as described below.
:variants: *(mendatory)* A list of additionnal commandline parameters to add to the execution command to create variants. For example, it can be a list of input files or a list of flags to choose an algorithms. If you don't have variants you can set it to `[""]`.
:variant_names: *(mendatory)* A list of names for the variants. It should be as long as the previous `variants` list.  If you don't have variants you can set it to `[""]`.

```{code-block} toml
:caption: Example of application
[[benchmarks.apps]]
name = "App1"
id = "app1"
root_dir = "app1"
exec_cmd = "app1 -flag <exec_flags> <variants>"
variants = ["../../input1.dat", "../../input2.dat"]
variant_names = ["rand", "caseX"]
```

:::{warning}
You need to declare all the applications of a benchmark before delaring the next benchmark (proceed in the exact same way).
:::

## Exploration space

After the benchmarks you can describe the exploration space. For now only execution flags that take a value can be explored :

```{code-block} toml
[exploration-space]
```

This first line indicates the start of the description of the exploration space.

Then we declare each execution flag with a block like this :

```{code-block} toml
[[exploration-space.execflags]]
name = "--flag"
values = ["val1", "val2"]
```

During the exploration each flag will take each possible value listed.

For compiler flags :

```{code-block} toml
[[exploration-space.compileflags]]
name = "-O3"
```

In both cases, flags without values will be toggled on or off.

For environment variables :

```{code-block} toml
[[exploration-space.envvars]]
name = "OMP_NUM_THREADS"
id = "th"
values = [1, 2]
```

The id is used as a short hand to name the configuration.

For commands that change the environment :

```{code-block} toml
[[exploration-space.envcmd]]
name = "sudo /usr/sbin/wrmsr -a 0x1A4 "
id = "prefetch"
values = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]
reset = 0
```
The name is the command, the id is required (to be used in the configurations'names) and an additional reset value must be specified.
At the end of the exploration the command will use the reset value which should result in a friendly environment fo the next user.

## Metrics

Metrics are gathered by instrumenting the code either manually or automatically. They are written in seperate files in different formats. CORHPEX can read these metrics and compute new ones thanks to dedicated aggregators.

For an aggregator to be created and used by CORHPEX it only needs to have a table in the configuration file:

```{code-block} toml
:caption: Metric aggregator definition
[metrics.likwid]

[metrics.computed]
```

Below are detailed explainations about how to use the LIKWID aggregator and compute new metrics.

### Likwid

Likwid has 3 unique parameters defined in the option table:
:groups: *(mendatory)* A list of groups of metrics to measure with likwid (see the list with `likwid-perfctr -a`)
:use_api: *(optional)* A boolean telling to use likwid's marker API or not. Default is false. See [Likwid marker API](https://github.com/RRZE-HPC/likwid/wiki/LikwidAPI-and-MarkerAPI)
:mode: *(optional)* Set how MSR registers are accessed, 0=direct, 1=accessDaemon. Default is 0 (direct access).

```{code-block} toml
:caption: Example likwid options
[metrics.likwid.options]
groups = ["ENERGY"]
use_api = true
mode = 0
```

Likwid will produce CSV files containing multiple tables. To read the values you are interested in you need to identify in which table, which field (line) and which columns these values are.

A metrics is therefore specified by the followig fields:
:id: *(mendatory)* The name (identifier) of the metric.
:section: *(mendatory)* The first part that will identify the table of interest. It is the first 3 fields of the line starting with `TABLE` which signals the start of the table.
:group: *(mendatory)* The second part that will identify the table of interest. It is a list of the names of the metric groups the metrics belongs to.
:fields: *(mendatory)* The list of fields (lines) that make up the metric. When the list is longer than one, the metrics are summed.
:cols: *(mendatory)* The list of columns to read the metric (on the selected line). When the list is longer than one, the metrics are summed.

A metric can be made of the sum of several fields because on some systems energy is measures are split betwwen DRAM and cores. Likewise it can be the sum of multiple columns because on some systems likwid measure energy per NUMA node.

You should run `likwid-perctr -C 0-max_th -g ENERGY -o likwid_out.csv sleep 1` on the target system and inspect the CSV file to fill this section correctly.

```{code-block} toml
:caption: Likwid metric example
[[metrics.likwid.metrics]]
id = "energy"
section = "TABLE,Region Compute,Group 1 Metric"
groups = ["ENERGY"]
fields = ["Energy [J]"]
cols = [1]
```

### Computed metrics

After the aggregators that measure the system you can add computed metric as follow:
:id: *(medatory)* The name (identifier) of the metric.
:expr: *(mendatory)* The expression to compute the metric using the ids of previously defined metrics. It supports basic operations without parentheses.

```{code-block} toml
:caption: Computed metric example
[[metrics.computed]]
id = "edp"
expr = "rdtsc*energy"
```

:::{tip}
You can "chain" computed metrics. For example, if you get energy as 2 seperate metrics `energy_memory` and ` energy_cores` and want to compute the `edp` you can first compute `energy_tot` as `energy_memory+energy_cores` then the `edp` as ` energy_tot*time`.
:::


(heading-target)=
## Exploration algorithms

### Exhaustive exploration

Value of `algo` is `all`. There is nothing else configure.

### Genetic algorithm

Value of `algo` is `ga`.

The genetic algorithm has the following parameters:
:population: *(optional)* The size of the population. Default is 10.
:generations: *(optional)* The number of generations. Default is 10.
:crossover: *(optional)* The probability of crossover. Default is 0.9.
:mutation: *(optional)* The probability of mutations. Default is 0.1.
:seed_value: *(optional)* The seed for random generation.
:target: *(mendatory)* The target metric to optimize. It must be in the list of metrics y collect.
:target_stat: *(mendatory)* The statistic to optimize on the target metric's meta-repetitions. It can be `med` for median or `mean`.

```{code-block} toml
:caption: GA example
[algo_params]
pop = 50
gen = 10
cross = 0.8
mut = 0.2
target = "edp"
target_stat = "med"
```

### Bayesian optimization

Value of `algo` is `bo`.

For this algorithm there are multiple parts to configure.

First is the bayesian optimization global parameters in the table `[algo_params]`:
:init_points: The number of random points to initialize the algorithm.
:n_iter: The number of iterations.
:acquisition_func.xi: *(optional, only relevent for `poi` and `ei`)* Same as kappa.
:seed_value: *(optional)* The seed for random generation.
:target: *(mendatory)* The target metric to optimize. It must be in the list of metrics y collect.
:target_stat: *(mendatory)* The statistic to optimize on the target metric's meta-repetitions. It can be `med` for median or `mean`.
:save: *(optional)* Boolean indicating whether to save the model trained by the optimizer.

Then, you can tune the acquisition function which is used to determine which point to sample next. It is configured in the `[algo_param.acquisition_func]` table:
:acquisition_func.kind: The aquisition function name. It can be `ucb` for Upper Confidence Bound, `poi` for Probability Of Improvement or `ei` for Expected Improvement.
:acquisition_func.kappa: *(optional, only relevent for `ucb`)* Floating point value that governs the exploration/exploitation tradeoff. Lower prefers exploitation, higher prefers exploration.

Finally, you can tune the gaussian process which is used to model the application's metrics behaviour on the design space. It is configured in the `[algo_param.gp]` table:
:model: Then name of the gaussian process model to use from the [Surrogate Model Toolbox](https://smt.readthedocs.io/en/latest/_src_docs/surrogate_models/gpr.html) (SMT). One of `KRG`, `KPLS`, `KPLSK`, `GPX`, `GEKPLS`, `MGP` and `SGP`.
:params.x: You can parametrize the model with any option available according to SMT documentation. See the example below. 

```{code-block} toml
:caption: BO example
[algo_params]
init_points=10
n_iter=50
alpha=0.1
target = "energy"
target_stat = "med"
seed_value = 0
save = true

[algo_params.acquisition_func]
kind="ucb"
kappa = 3

[algo_params.gp]
model = "KRG"
params.corr = "matern52"
params.theta0 = [0.1]
params.print_global = false
```
