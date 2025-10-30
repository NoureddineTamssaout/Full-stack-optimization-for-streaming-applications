#-----------------------------------------------------------------------------
# Copyright 2025 IFPEN (www.ifpenergiesnouvelles.com) Inria (inria.fr)
# See the top-level LICENSE file for details.
#-----------------------------------------------------------------------------

from .ExhaustiveExplorer import ExhaustiveExplorer
from .GAExplorer import GAExplorer
from .BayesianOptimExplorer import BayesianOptimExplorer
from .LikwidAggregator import LikwidAggregator
from .ComputedAggregator import ComputedAggregator
from .MetaAggregator import MetaAggregator
from .Configuration import Configuration
from .SQLiteDBProxy import SQLiteDBProxy
from .internal import _state
import logging
from logging.handlers import RotatingFileHandler
import os
from .RLExplorer import RLExplorer
import logging
logger = logging.getLogger(__name__)


def setup_logging(lvl="info"):
    lvl_table = {"debug": logging.DEBUG, "info": logging.INFO}

    file_handler = RotatingFileHandler(
                os.getcwd() + '/corhpex.log',
                maxBytes=204800000,
                backupCount=5
            )
    fmt = logging.Formatter('%(asctime)s - %(levelname)s %(name)s %(message)s')
    file_handler.setFormatter(fmt)

    corhpex_logger = logging.getLogger('corhpex')
    corhpex_logger.addHandler(file_handler)
    corhpex_logger.setLevel(lvl_table[lvl])
    corhpex_logger.handlers[0].doRollover()


def use_db(db_file):
    """
    Initialize a Db_Proxy connected to the db_file

    Args:
        db_file (str): Path to the sqlite database file
    """
    _state["current_db_proxy"] = SQLiteDBProxy(db_file)

def save_experiment(config):
    _state["current_config"] = config
    if _state["current_db_proxy"] is not None:
        _state["current_db_proxy"].add_experiment(config)
    else:
        logger.error("You don't have a database.")


def run_experiment(xp_name, **kwargs):
    """
    Run the experiment with given name

    Args:
        xp_name (str): The name of the experiment to run
    """
    # Check the loaded configuration and load the right one if possible
    if (_state["current_config"] and xp_name != _state["current_config"].name) or _state["current_config"] is None:
        _state["current_config"] = get_experiment_config(xp_name)
        if _state["current_config"] is None:
            logger.error("No experiment named " + xp_name + " in database.")
            exit(1)

    # Create the explorer
    metaaggregator = MetaAggregator(_state["current_config"])

    for k in _state["current_config"].metrics.keys():
        aggregator = _state["aggregator_register"][k](_state["current_config"])
        metaaggregator.add(aggregator)

    algo = _state["current_config"].algo
    explorer = _state["explorer_register"][algo](metaaggregator, _state["current_config"], **kwargs)

    # Run the exploration
    explorer.run()


def list_aggregators():
    """
    Print a list of the aggregators available
    """
    print("Aggregators")
    for k in __aggregator_register.keys():
        print(k)

def list_explorers():
    """
    Print a list of the explorers available
    """
    print("Explorers")
    for k in __explorer_register.keys():
        print(k)

def register_aggregator(name, aggregator_class):
    """
    Add an aggregator to the register to make it available

    Args:
        name (str): The name of the aggregator. It must be different than other names registered.
        aggregator_class (BaseAggregator): A class that inherits from BaseAggregator
    """
    _state["aggregator_register"][name] = aggregator_class

def register_explorer(name, explorer_class):
    """
    Add an explorer to the register to make it available

    Args:
        name (str): The name of the explorer. It must be different than other names registered.
        explorer_class (BaseExplorer): A class that inherits from BaseExplorer
    """
    _state["explorer_register"][name] = explorer_class

def explorer_from(configuration, **kwargs):
    """
    Create an Explorer from a configuration object

    Args:
        configuration (Configuration): A configuration object
        kwargs (dict): Additional keyword arguments for the explorer creation (see specific explorers arguments)

    Returns:
        BaseExplorer: An explorer object that inherits from BaseExplorer
    """
    metaaggregator = MetaAggregator(configuration)

    for k in configuration.metrics.keys():
        aggregator = _state["aggregator_register"][k](configuration)
        metaaggregator.add(aggregator)

    algo = configuration.algo
    explorer = _state["explorer_register"][algo](metaaggregator, configuration, **kwargs)

    return explorer

def list_experiments(show=False):
    if _state["current_db_proxy"] is None:
        logger.error("No database loaded")
    xps = _state["current_db_proxy"].get_experiments()
    if show:
        for xp in xps:
            print(xp)
    return xps

def get_experiment_config(name):
    if _state["current_db_proxy"] is None:
        logger.error("No database loaded")
    return _state["current_db_proxy"].get_experiment_config(name)

def get_app_metrics(app_id):
    if _state["current_db_proxy"] is None:
        logger.error("No database loaded")
    return _state["current_db_proxy"].get_all_app_metrics(app_id)

def get_all_metrics():
    if _state["current_db_proxy"] is None:
        logger.error("No database loaded")
    return _state["current_db_proxy"].get_all_metrics()

def get_empty_metrics():
    if _state["current_db_proxy"] is None:
        logger.error("No database loaded")
    return _state["current_db_proxy"].get_empty_metrics()

def get_metrics_by_ids(l):
    if _state["current_db_proxy"] is None:
        logger.error("No database loaded")
    return _state["current_db_proxy"].get_metrics_by_ids(l)
