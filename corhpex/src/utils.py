#-----------------------------------------------------------------------------
# Copyright 2025 IFPEN (www.ifpenergiesnouvelles.com) Inria (inria.fr)
# See the top-level LICENSE file for details.
#-----------------------------------------------------------------------------

import subprocess
import logging
logger = logging.getLogger(__name__)

def exec_cmd(cmd, env=None):
    logger.debug(cmd)
    p = subprocess.run(cmd, capture_output=True, shell=True, text=True, env=env)
    return p.stdout
