#-----------------------------------------------------------------------------
# Copyright 2025 IFPEN (www.ifpenergiesnouvelles.com) Inria (inria.fr)
# See the top-level LICENSE file for details.
#-----------------------------------------------------------------------------

from .BaseAggregator import BaseAggregator
from .internal import _state
import re
import numpy as np
import os
from copy import deepcopy
from functools import reduce
import operator
import logging
logger = logging.getLogger(__name__)

stat_fn = dict()
stat_fn["med"] = np.median
stat_fn["mean"] = np.mean


class MetaAggregator(BaseAggregator):
    """
    Aggregator to combine multiple aggregators

    Attributes:
        config (Configuration): the exploration configuration
        _store (dict of ()): Dictionnary to store metrics already read, inner aggregators should use the same
        aggregators: a list of aggregators
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self._store = _state["current_db_proxy"]

        self.aggregators = []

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
        instrumented_cmd = cmd
        logger.debug(instrumented_cmd)
        if self.aggregators:
            for aggreg in self.aggregators:
                instrumented_cmd = aggreg.instrument_cmd(instrumented_cmd, config, env)
        return instrumented_cmd

    def handle_measures(self, a, v, id_str):
        """
        Cleanup measure files

        Args:
            a (dict): The application
            v (int): The index of the variant
            id_str (str): The configuration identifier string
        """
        if self.aggregators:
            for aggreg in self.aggregators:
                aggreg.handle_measures(a,v,id_str)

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
        metrics = self.get_app_config_metric(b, a, config)
        metrics_stats = deepcopy(metrics)

        for i in range(len(metrics)):
            for m,v in metrics[i].items():
                metrics_stats[i][m] = [stat_fn[fn_id](v) for fn_id in self.config.res_stats]

        return metrics_stats

        # if self.aggregators:
        #     res = self.aggregators[0].get_app_config_metric_stat(b, a, config)
        #     for aggreg in self.aggregators[1:]:
        #         r = aggreg.get_app_config_metric_stat(b, a, config)
        #         for i in range(len(res)):
        #             res[i] = {**res[i], **r[i]}
        #     return res
        # return []

    def get_app_config_metric(self, b, a, config):
        """
        Return the lists of metric metarepetitions for a pair of application and configuration

        Args:
            b (dict): the benchmark description
            a (dict): the application description
            config (dict): the configuration (design) to execute

        Returns:
            A list of one dict containing the target statistic wrapped in a one item list for all
            the metrics collected labeled by metric
        """
        metrics = []
        config_id = self.config.get_conf(config)
        for i,v in enumerate(a["variants"]):
            app_id = b["id"] + "_" + a["id"] + "_" + a["variant_names"][i]
            metrics.append(self._store.get_app_config_metrics(app_id, config_id))

            if not metrics[i]:
                res = dict()
                for aggreg in self.aggregators:
                    r = aggreg.get_app_config_metric(b, a, config)
                    logger.debug(r)
                    res = {**res, **r[i]}
                metrics[i] = res

        return metrics

    def app_config_was_evaluated(self, b, a, config):
        """
        Return True only if the configuration was evaluated

        Args:
            b (dict): the benchmark description
            a (dict): the application description
            config (dict): the configuration (design) to execute
        """
        metrics = []
        config_id = self.config.get_conf(config)
        for i,v in enumerate(a["variants"]):
            app_id = b["id"] + "_" + a["id"] + "_" + a["variant_names"][0]
            m = self._store.get_app_config_metrics(app_id, config_id)
            metrics.append(bool(m))

        return reduce(operator.and_, metrics, True)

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
        ids = []
        for a in self.aggregators:
            ids = ids + a.get_metrics_ids()

        return ids
