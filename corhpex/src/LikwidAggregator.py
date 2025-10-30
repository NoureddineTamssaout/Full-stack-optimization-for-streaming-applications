#-----------------------------------------------------------------------------
# Copyright 2025 IFPEN (www.ifpenergiesnouvelles.com) Inria (inria.fr)
# See the top-level LICENSE file for details.
#-----------------------------------------------------------------------------

from .BaseAggregator import BaseAggregator
import re
import numpy as np
import os
from .utils import exec_cmd
import logging
logger = logging.getLogger(__name__)

stat_fn = dict()
stat_fn["med"] = np.median
stat_fn["mean"] = np.mean


class LikwidAggregator(BaseAggregator):
    """
    Aggregator for Likwid data in CSV format

    Attributes:
        config (Configuration): the exploration configuration
        _store (dict of ()): Dictionnary to store metrics already read
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "likwid" 
        

    def _get_pinning(self, nb_threads, env, physical=False):
        """
        Create the list of HWthreads to use given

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
        l = exec_cmd(dir_path + "/../thread-binding-generator/bindings-gen " + p + str(pkg_f) + " " + str(die_f) + " " + str(l3_f) + " " + str(smt_f))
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
        nb_threads = int(env.get("OMP_NUM_THREADS", 1))
        # execution to measure perf counters
        bindings = self._get_pinning(nb_threads, env)
        perfcounters = self.config.metrics["likwid"]
        # For now we onlysupport likwid
        # This is NOT extensible
        # Use a compact (everything first) thread binding policy by default
        # if the number of threads is not set use one thread by default
        prefix = "likwid-perfctr -C " + bindings
        #prefix = "likwid-perfctr"
        #if perfcounters["options"]["use_api"]:
            #prefix += " -m"

        instr_cmd = cmd
        for g in perfcounters["options"]["groups"]:
            group = " -M " + str(perfcounters["options"]["mode"]) + " -o likwid_" + g + "_<metarep>.csv -g " + g + " "
            instr_cmd = prefix + group + cmd
        return instr_cmd

    def handle_measures(self, a, v, id_str):
        """
        Cleanup measure files

        Args:
            a (dict): The application
            v (int): The index of the variant
            id_str (str): The configuration identifier string
        """
        # Move the likwid files to the correct location with an appropiate name that reflects the configuration
        perfcounters = self.config.metrics[self.name]
        for i in range(self.config.meta_rep):
            for g in perfcounters["options"]["groups"]:
                filename = "likwid_" + g + "_" + str(i) + "_" + a["id"] + "_" + a["variant_names"][v] + "_" + id_str + ".csv"
                exec_cmd("mv likwid_" + g + "_" + str(i) + ".csv " + a["time_dir"] + "/" + filename)




    def _get_counter_from_file(self, filename, section, field, col):
        """
        Return the value of the desired field in a given file

        If several fields and columns are specifed, they are summed

        Attributes:
            filename (str): the name of the file
            section (str): the section of file to target

        Returns:
            float: The value for the desired app with a configuration
        """
        value = 0
        pattern_section = re.compile("(" + section +").*")
        with open(filename, "r") as f:
            in_section = False
            # for each line of the file
            for l in f:
                # if we are in the section
                if in_section:
                    # split the columns
                    fields = l.split(",")
                    # for each field
                    for i,fld in enumerate(field):
                        if fields[0] == "TABLE":
                            in_section= False
                        # if the first column is the current field
                        if fld == fields[0]:
                            # add the value of the field and move on to the next field
                            if fields[col[i]].isprintable():
                                value += float(fields[col[i]])
                else:
                    if pattern_section.search(l):
                        in_section = True

        return value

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

            # If the application-variant-config metrics where never stored do it
            # if entry_id not in self._store:
            #     self.__store_app_config_metric(b, a, config)

            # Get the statistics for each metric
            for m in self.config.metrics["likwid"]["metrics"]:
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

            # If the application-variant-config metrics where never stored do it
            res.append(self.__store_app_config_metric(b, a, config))

            # Get the values for each metric
            # for m in self.config.metrics["likwid"]["metrics"]:
            #     res_tmp[m["id"]] = self._store[entry_id][m["id"]]

            # res.append(res_tmp)
            #res.append(self._store[entry_id])

        return res

    def __store_app_config_metric(self, b, a, config):
        """
        Read metrics values and store them in _store

        Args:
            b (dict): the benchmark description
            a (dict): the application description
            config (dict): the configuration (design) to execute
        """

        config_id = self.config.get_conf(config)

        id_str = self.config.get_conf(config)

        res = dict()
        for i,v in enumerate(a["variants"]):
            app_id = b["id"] + "_" + a["id"] + "_" + a["variant_names"][i]
            filename_var = "_" + a["id"] + "_" + a["variant_names"][i] + "_" + id_str
            entry_id = self._entry_id(b["id"], a["id"] + "_" + a["variant_names"][i], id_str)

            for m in self.config.metrics["likwid"]["metrics"]:
                res[m["id"]] = []
                for k in range(self.config.meta_rep):
                    filename = "likwid_" + m["groups"][0] + "_" + str(k) + filename_var + ".csv"
                    res[m["id"]].append(self._get_counter_from_file(a["time_dir"] + "/" + filename, m["section"], m["fields"], m["cols"]))

                #self._store[entry_id][m["id"]] = values
            self._store.add_app_config_metrics(app_id, config_id, res)
        return res

    def app_config_was_evaluated(self, b, a, config):
        """
        Return True only if the configuration was evaluated

        Args:
            b (dict): the benchmark description
            a (dict): the application description
            config (dict): the configuration (design) to execute
        """
        id_str = self.config.get_conf(config)

        for i,v in enumerate(a["variants"]):
            filename_var = "_" + a["id"] + "_" + a["variant_names"][i] + "_" + id_str
            entry_id = self._entry_id(b["id"], a["id"] + "_" + a["variant_names"][i], id_str)

            # If the application-variant-config metrics where never stored do it
            for m in self.config.metrics["likwid"]["metrics"]:
                if entry_id not in self._store:
                    for k in range(self.config.meta_rep):
                        filename = "likwid_" + m["groups"][0] + "_" + str(k) + filename_var + ".csv"
                        if not os.path.isfile(a["time_dir"] + "/" + filename):
                            return False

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


    def get_metrics_ids(self):
        """
        Return:
            A list of strings that are metric ids
        """
        return [ m["id"] for m in self.config.metrics["likwid"]["metrics"]]
