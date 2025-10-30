#-----------------------------------------------------------------------------
# Copyright 2025 IFPEN (www.ifpenergiesnouvelles.com) Inria (inria.fr)
# See the top-level LICENSE file for details.
#-----------------------------------------------------------------------------

from corhpex import BaseAggregator
import subprocess 
import re
import numpy as np
import os
import logging
logger = logging.getLogger("corhpex." + __name__)

stat_fn = dict()
stat_fn["med"] = np.median
stat_fn["mean"] = np.mean

def exec_cmd(cmd, env=None):
    logger.debug(cmd)
    p = subprocess.run(cmd, capture_output=True, shell=True, text=True, env=env)
    return p.stdout

class StreamPUAggregator(BaseAggregator):
    """
    Aggegator for metrics that the application dumps on stdout
    Located by the line number and the word in the line
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)



    def _get_pinning(self, nb_threads, env, physical=False):
        """
        Create the list of HWthreads to use

        Args:
            nb_threads (int): The number of OMP threads
            physical (bool): True if physical indices should be used false otherwise (logical indices)

        Returns:
            str: A comma separated list of PU index
        """
        pkg_f = env.get("SPX_PKG_FIRST", 1)
        die_f = env.get("SPX_DIE_FIRST", 1)
        l3_f = env.get("SPX_L3_FIRST", 1)
        smt_f = env.get("SPX_SMT_FIRST", 1)

        p = "-p " if (physical) else ""

        dir_path = os.path.dirname(__file__)
        l = exec_cmd(dir_path + "/corhpex/thread-binding-generator/bindings-gen " + p + str(pkg_f) + " " + str(die_f) + " " + str(l3_f) + " " + str(smt_f))
        logger.debug(nb_threads)
        logger.debug(l)

        l = l.rstrip().split(" ")
        s = ""
        if len(l) < nb_threads:
            logger.error(str(nb_threads) + " were required but only " + str(len(l)) + " were detected on the machine.")
            logger.error("Used " + str(len(l)) + " threads to continue the execution. Check you configuration.")
        for i in range(min(nb_threads,len(l))):
            s += l[i] + ","
        return s.rstrip(",")

    def instrument_cmd(self, cmd, config, env):
        """
        Return the instrumented command

        Use the placeholder `<metarep>` to distinguish metarepetitions

        Args:
            cmd (str): the command
            config (dict): the configuration for the execution
            env (dict): the environnement used to execute the command

        Return:
            The instrumented command as a string.
        """
        # Retrive thread bindings
        nb_threads = int(env.get("OMP_NUM_THREADS", 1))
        bindings = self._get_pinning(nb_threads, env)

        # Bind threads to core
        #prefix = "taskset -c " + str(bindings) + " "
        #prefix = "taskset" 
        # Redirect output to file
        output = ">profile_streampu_<metarep>.txt"
        #instr_cmd = prefix + cmd + output
        # to use simultaneously with likwid uncomment the following line
        instr_cmd = cmd + output
        return instr_cmd

    
    def handle_measures(self, a, v, id_str):
        """
        Cleanup measure files

        Args:
            a (dict): The application
            v (int): The index of the variant
            id_str (str): The configuration identifier string
        """
        # Move the streampu files to the correct location with an appropiate name that reflects the configuration
        for i in range(self.config.meta_rep):
            filename = "profile_streampu" + str(i) + "_" + a["id"] + "_" + a["variant_names"][v] + "_" + id_str + ".txt"
            exec_cmd("mv profile_streampu_" + str(i) + ".txt " + a["time_dir"] + "/" + filename)








   

            

    def read_score(self, file_name, line, word):
        """
        Read the score from file (starting from the BEGIN_METRICS_BLOCK marker).

        Args:
            file_name (str): the file to read from
            line (int): the line number after BEGIN_METRICS_BLOCK (1-indexed)
            word (int): the word number in that line (1-indexed)

        Returns:
            float: the extracted score
        """
        r = 0
        print(file_name)

        with open(file_name) as file_in:
            lines = file_in.readlines()

        # Find the index of the BEGIN_METRICS_BLOCK
        for i, l in enumerate(lines):
            if "===BEGIN_METRICS_BLOCK===" in l:
                start_index = i + 1  # start reading after the marker
                break

        r = lines[start_index + line - 1].split()[word - 1]
        return float(r)





    def get_app_config_metric_stat(self, b, a, config):
        """
        Return the statistics for a pair of application and configuration

        Args:
            b (dict): the benchmark description
            a (dict): the application description
            config (dict): the configuration (design) to execute

        Returns:
            A list of dicts containing the lists of statistics labeled by metric.
            In the top level list, an item correspnds to a variant of the application.
            In the last level list, an item corresponds to a statistic ordered as in `stat_fn`
        """
        id_str = self.config.get_conf(config)

        res = []
        for i,v in enumerate(a["variants"]):
            filename_var = "_" + a["id"] + "_" + a["variant_names"][i] + "_" + id_str
            entry_id = self._entry_id(b["id"], a["id"] + "_" + a["variant_names"][i], id_str)
            res_tmp = dict()

            self.__store_app_config_metric(b, a, config)

            # Get the statistics for each metric
            for m in self.config.metrics["streampu"]:
                values = self._store[entry_id][m["id"]]
                res_tmp[m["id"]] = [stat_fn[fn_id](values) for fn_id in self.config.res_stats]

            res.append(res_tmp)

        return res

    def get_app_config_metric(self, b, a, config):
        """
        Return the lists of metric metarepetitions for a pair of application and configuration

        Args:
            b (dict): the benchmark description
            a (dict): the application description
            config (dict): the configuration (design) to execute

        Returns:
            A list of one dict containing the target statistic wraped in a one item list for all
            the metrics collected labeled by metric
        """
        id_str = self.config.get_conf(config)

        res = []
        for i,v in enumerate(a["variants"]):
            filename_var = "_" + a["id"] + "_" + a["variant_names"][i] + "_" + id_str
            entry_id = self._entry_id(b["id"], a["id"] + "_" + a["variant_names"][i], id_str)
            # res_tmp = dict()

            # Store metrics
            self.__store_app_config_metric(b, a, config)

            # Get the values for each metric
            # for m in self.config.metrics["computed"]:
            #     res_tmp[m["id"]] = self._store[entry_id][m["id"]]

            res.append(self.__store_app_config_metric(b, a, config))

        return res

    def __store_app_config_metric(self, b, a, config):
        """
        Read metrics values and store them in _store

        Args:
            b (dict): the benchmark description
            a (dict): the application description
            config (dict): the configuration (design) to execute
        """
        id_str = self.config.get_conf(config)

        res = dict()
        for i,v in enumerate(a["variants"]):
            app_id = b["id"] + "_" + a["id"] + "_" + a["variant_names"][i]
            entry_id = self._entry_id(b["id"], a["id"] + "_" + a["variant_names"][i], id_str)

            for m in self.config.metrics["streampu"]:
                res[m["id"]] = []
                for k in range(self.config.meta_rep):
                    filename_var = a["time_dir"] + "/" + "profile_streampu" + str(k) + "_" + a["id"] + "_" + a["variant_names"][i] + "_" + id_str + ".txt"
                    res[m["id"]].append(self.read_score(filename_var, m["line"], m["word"]))
            self._store.add_app_config_metrics(app_id, id_str, res)
        return res


    def app_config_was_evaluated(self, b, a, config):
        """
        Return True only if the configuration was evaluated

        Args:
            b (dict): the benchmark description
            a (dict): the application description
            config (dict): the configuration (design) to execute
        """
        return True

    def write_stats_to_csv(self, metric_id):
        """
        Write the statistics of a metric to a CSV file

        Args:
            metric_id (str): the identifier of the metric
        """
        for k,fn_id in enumerate(self.config.res_stats):
            res_id = 0
            with open(self.config.res_dir +'/' + metric_id + '_' + fn_id +'.csv', "w") as outputFile:

                storage = dict()
                headers = []
                for e,v in self._store.items():
                    if e[0] in storage:
                        storage[e[0]].append(stat_fn[fn_id](v[metric_id]))
                    else:
                        storage[e[0]] = []
                    if e[1] not in headers:
                        headers.append(e[1])

                # Write headers
                outputFile.write("apps")
                for h in headers:
                    outputFile.write("," + h)
                outputFile.write("\n")

                # Write values
                for a,v in storage.items():
                    outputFile.write(a)
                    for e in v:
                        outputFile.write(",{:.3f}".format(e))

    def add(self, aggreg):
        aggreg._store = self._store
        self.aggregators.append(aggreg)

    def get_metrics_ids(self):
        """
        Return:
            A list of strings that are metric ids
        """
        return [ m["id"] for m in self.config.metrics["streampu"]]
