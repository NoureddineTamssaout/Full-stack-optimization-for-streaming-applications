#-----------------------------------------------------------------------------
# Copyright 2025 IFPEN (www.ifpenergiesnouvelles.com) Inria (inria.fr)
# See the top-level LICENSE file for details.
#-----------------------------------------------------------------------------

import argparse
import os
from corhpex.src.RLExplorer import RLExplorer
import corhpex

corhpex.register_explorer("RL", RLExplorer)

from StreamPUAggregator import StreamPUAggregator

def pruning(config, entry_point="pre_exec"):
    return False

def main():
    # Parse command line arguments
    parser = argparse.ArgumentParser()
    parser.add_argument('configfile', type=str, nargs=1, default="", help='name of the config file to use, mendatory')

    args = parser.parse_args()

   
    corhpex.setup_logging("debug") 
    corhpex.use_db("example.db")

    corhpex.register_aggregator("streampu", StreamPUAggregator)

    if args.configfile[0] == "":
        raise Exception("You must provide a configuration file")

    explo_config = corhpex.Configuration(args.configfile[0])
    corhpex.save_experiment(explo_config)
    xps = corhpex.list_experiments()

    # Run the exploration
    corhpex.run_experiment(xps[0])

main()


