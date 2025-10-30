#-----------------------------------------------------------------------------
# Copyright 2025 IFPEN (www.ifpenergiesnouvelles.com) Inria (inria.fr)
# See the top-level LICENSE file for details.
#-----------------------------------------------------------------------------

from .ExhaustiveExplorer import ExhaustiveExplorer
from .GAExplorer import GAExplorer
from .BayesianOptimExplorer import BayesianOptimExplorer
from .LikwidAggregator import LikwidAggregator
from .ComputedAggregator import ComputedAggregator

_state = {
    "explorer_register": {
        "ga": GAExplorer,
        "bo": BayesianOptimExplorer,
        "all": ExhaustiveExplorer
    },
    "aggregator_register": {
        "likwid": LikwidAggregator,
        "computed": ComputedAggregator
    },
    "current_config": None,
    "current_db_proxy": None

}
