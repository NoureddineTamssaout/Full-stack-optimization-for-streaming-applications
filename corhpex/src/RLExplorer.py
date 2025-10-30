#-----------------------------------------------------------------------------
# Copyright 2025 IFPEN (www.ifpenergiesnouvelles.com) Inria (inria.fr)
# See the top-level LICENSE file for details.
#-----------------------------------------------------------------------------

from .BaseExplorer import BaseExplorer
from .space_iterators import MultiSpaceExplorer, BenchAppIter
from .utils import exec_cmd
import os
import random
import subprocess
import numpy as np
import pickle
import logging
import sys
from collections import deque
import torch
import torch.nn as nn
import torch.optim as optim
import torch.nn.functional as F

logger = logging.getLogger(__name__)

class DQN(nn.Module):
    """
    Deep Q-Network for reinforcement learning
    """
    def __init__(self, state_size, action_size, hidden_size=128):
        super(DQN, self).__init__()
        self.fc1 = nn.Linear(state_size, hidden_size)
        self.fc2 = nn.Linear(hidden_size, hidden_size)
        self.fc3 = nn.Linear(hidden_size, hidden_size)
        self.fc4 = nn.Linear(hidden_size, action_size)
        
    def forward(self, x):
        x = F.relu(self.fc1(x))
        x = F.relu(self.fc2(x))
        x = F.relu(self.fc3(x))
        return self.fc4(x)

class ReplayBuffer:
    """
    Experience replay buffer for storing transitions
    """
    def __init__(self, capacity):
        self.buffer = deque(maxlen=capacity)
    
    def push(self, state, action, reward, next_state, done):
        self.buffer.append((state, action, reward, next_state, done))
    
    def sample(self, batch_size):
        transitions = random.sample(self.buffer, batch_size)
        return zip(*transitions)
    
    def __len__(self):
        return len(self.buffer)

class RLExplorer(BaseExplorer):
    """
    Reinforcement Learning Explorer for optimization problems
    Based on the same philosophy as BayesianOptimExplorer
    """

    def __init__(self, *args, **kwargs):
        # See BaseExplorer.__init__()
        super().__init__(*args, **kwargs)

        # necessary to reset compiler settings
        self.dir_pre_bench_hook = ""
        
        # separator used to construct id for configurations
        # feel free to improve this part
        self.sep = "::"

        # these arrays enable defining a configuration from a vector of configuration
        # size_parameters parameterizes the size of the search space
        # size_parameters is useful for RL to create initial population or set possible mutations / state changes
        # name_parameters serves to construct a configuration from a vector
        self.size_parameters = []
        self.name_parameters = []
        
        # used by the RL to call the evaluation on a target ba
        self.bench = ""

        # Set default RL parameters if none are provided in the config
        if self.config.algo_params == {}:
            self.config.algo_params = {
                "n_episodes": 1000,
                "max_steps_per_episode": 50,
                "target": "rdtsc",
                "target_stat": "med",
                "seed_value": 0,
                "learning_rate": 0.001,
                "epsilon_start": 1.0,
                "epsilon_end": 0.01,
                "epsilon_decay": 0.995,
                "gamma": 0.99,
                "batch_size": 32,
                "memory_size": 10000,
                "target_update": 100,
                "hidden_size": 128
            }

        # Initialize RL components
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.state_size = 0  # Will be set in _parametrize_space
        self.action_size = 0  # Will be set in _parametrize_space
        self.q_network = None
        self.target_network = None
        self.optimizer = None
        self.memory = ReplayBuffer(self.config.algo_params["memory_size"])
        self.epsilon = self.config.algo_params["epsilon_start"]
        self.steps_done = 0
        
        # Current state and best configuration tracking
        self.current_state = None
        self.best_score = float('-inf')
        self.best_config = None
        
        # Default model id for logging
        self.rl_id = "DQN"

        # Check the configuration to fail early
        if len(self.config.benchmarks) != 1 or len(self.config.benchmarks[0]["apps"]) != 1 or len(self.config.benchmarks[0]["apps"][0]["variants"]) != 1:
            sys.exit("The RL Explorer only supports executing a single application with a single variant.")

    def _get_reward(self, ba, **flat_config):
        """
        Get the reward (i.e. any group of counters) of a configuration applied to an app

        Args:
            ba (dict[str, dict]): The benchmark info and application
            flat_config (dict): The configuration to evaluate in a flat format

        Returns:
            float: The reward of the configuration
        """
        b = ba["b"]
        a = ba["a"]

        # transforms a flat configuration into a configuration that can be parsed and executed
        config = self._flat2conf(flat_config)

        # prune invalid configurations
        # return a reward of -1 for invalid configurations
        if self.prune(config, "pre_exec"):
            return -1.0

        if not self.aggregator.app_config_was_evaluated(b, a, config):
        
            # pre_exec directory when applying the second hook
            # buffered before executing the first hook
            os.chdir(self._root_exec_dir)

            # we also need an array of True of the size of
            # config["envvars"]
            # config["envcmd"]
            # to ensure that we systematically evaluate each point
            # envvars is used by pre_bench while envcmd is used by pre_exec
            envvars_array = [True for _ in range(len(config["envvars"]))]
            envcmd_array = [True for _ in range(len(config["envcmd"]))]
            for i, hook in enumerate(self.entry_points["pre_bench"]["hook"]):
                hook(config, envvars_array)

            os.chdir(b["root_dir"] + "/" + a["root_dir"])
            logger.debug("cd " + b["root_dir"] + "/" + a["root_dir"])
            for i, hook in enumerate(self.entry_points["pre_exec"]["hook"]):
                hook(config, envcmd_array)

            self._evaluate(config, ba)
            self._reset_envcmd()

        id_str = self.config.get_conf(config)

        # metric statistics for the reward
        measures = self.aggregator.get_app_config_metric_stat(b, a, config)[0]
        measure_id = self.config.algo_params["target"]
        fn_id = self.config.res_stats.index(self.config.algo_params["target_stat"])

        # higher is better reward (normalized)
        score = float(measures[measure_id][fn_id])
        if score > 0:
            reward = 1.0 / score
        else:
            reward = -1.0

        # Normalize reward to [0, 1] range for stability
        reward = max(0, min(1, reward))

        # full metrics for recording
        measures = self.aggregator.get_app_config_metric(b, a, config)[0]
        
        with open(self.config.res_dir + '/rl_explo_' + self.rl_id + "_" + measure_id + '_' + self.config.algo_params["target_stat"] + '.csv', 'a') as f:
            line = "RL " + str([round(v) for v in flat_config.values()]) + " " + id_str + " " + str(reward) + " " + str(measures)
            f.write(line + '\n')
            logger.debug("metrics: " + line)

        return reward

    def _flat2conf(self, flat_config):
        """
        Convert a flat configuration into a CORHPEX configuration

        This transformation is a bijection: there is a 1-1 association between vectors and CORHPEX configurations

        Args:
            flat_config (dict): The flat format configuration

        Returns:
            dict[str, dict]: The CORHPEX configuration associated to the vector
        """
        assert len(flat_config) == len(self.name_parameters)
        
        conf = {
            "compileflags": dict(),
            "execflags": dict(),
            "envvars": dict(),
            "envcmd": dict()
        }

        for key, value_idx in flat_config.items():
            subspace = key.split(self.sep)[0]
            dim = key.split(self.sep)[1]
            # subspace - execflags, compileflags, envvars, envcmd
            # dim - dimension: name of the parameter eg OMP_NUM_THREADS or SPX_HT

            # get value using vector with k / val in search space
            # list containing dict. One of them contains val as value under the key name
            subspace_dims = self.config.space[subspace]
            
            for d in subspace_dims:
                if d["name"] == dim:
                    assert(dim not in conf[subspace].keys())
                    # 2 scenarios: either values as a key or not
                    # if yes, we just return the values id as index in i["value"]
                    if "values" in d.keys():
                        conf[subspace][dim] = d["values"][int(value_idx)]
                    # otherwise we change true false depending on values id
                    else:
                        conf[subspace][dim] = bool(int(value_idx))
        return conf

    def _parametrize_space(self):
        """
        Compute the arrays `size_parameters` and `name_parameters`
        Also initialize the neural networks based on the space size

        Each dimension of `size_parameters` describes the size of the dimension of each parameter in the space
        Each dimension of `name_parameters` describes the parameter the associated dimension of `size_parameters`
        """
        # self.config.space 
        # 4 dictionaries: execflags, compileflags, envvars, envcmd
        for k in self.config.space.keys():
            for param in self.config.space[k]:
                size_param = 0
                name_param = str(k) + self.sep + str(param["name"])

                if "values" not in param.keys():
                    if "min" in param and "max" in param and "step" in param:
                        size_param = int((param["max"] - param["min"]) / param["step"]) + 1
                    else:
                        size_param = 2                
                else:
                    size_param = len(param["values"])
                                
                self.size_parameters.append(size_param)
                self.name_parameters.append(name_param)

        logger.info("space size: " + str(self.size_parameters))
        logger.info("space description:" + str(self.name_parameters))
        assert(len(self.size_parameters) == len(self.name_parameters))

        # Set state and action sizes for RL
        self.state_size = len(self.size_parameters)
        self.action_size = sum(self.size_parameters)  # Total number of possible actions across all parameters
        
        # Initialize neural networks
        self.q_network = DQN(self.state_size, self.action_size, self.config.algo_params["hidden_size"]).to(self.device)
        self.target_network = DQN(self.state_size, self.action_size, self.config.algo_params["hidden_size"]).to(self.device)
        self.optimizer = optim.Adam(self.q_network.parameters(), lr=self.config.algo_params["learning_rate"])
        
        # Initialize target network with same weights as main network
        self.target_network.load_state_dict(self.q_network.state_dict())

    def _state_to_vector(self, config_dict):
        """
        Convert a configuration dictionary to a state vector for the neural network

        Args:
            config_dict (dict): The configuration dictionary

        Returns:
            numpy.ndarray: The state vector
        """
        state = np.zeros(self.state_size)
        
        for i, param_name in enumerate(self.name_parameters):
            subspace = param_name.split(self.sep)[0]
            dim = param_name.split(self.sep)[1]
            
            if subspace in config_dict and dim in config_dict[subspace]:
                value = config_dict[subspace][dim]
                
                # Find the parameter definition
                for param in self.config.space[subspace]:
                    if param["name"] == dim:
                        if "values" in param.keys():
                            try:
                                state[i] = param["values"].index(value) / len(param["values"])
                            except ValueError:
                                state[i] = 0
                        else:
                            state[i] = 1 if value else 0
                        break
        
        return state

    def _action_to_config(self, action):
        """
        Convert an action index to a configuration dictionary

        Args:
            action (int): The action index

        Returns:
            dict: The flat configuration dictionary
        """
        flat_config = {}
        action_offset = 0
        
        for i, (param_name, param_size) in enumerate(zip(self.name_parameters, self.size_parameters)):
            if action_offset <= action < action_offset + param_size:
                flat_config[param_name] = action - action_offset
                break
            action_offset += param_size
        
        # Fill remaining parameters with random values
        for param_name, param_size in zip(self.name_parameters, self.size_parameters):
            if param_name not in flat_config:
                flat_config[param_name] = random.randint(0, param_size - 1)
        
        return flat_config

    def _select_action(self, state):
        """
        Select an action using epsilon-greedy policy

        Args:
            state (numpy.ndarray): The current state

        Returns:
            int: The selected action
        """
        if random.random() > self.epsilon:
            with torch.no_grad():
                state_tensor = torch.FloatTensor(state).unsqueeze(0).to(self.device)
                q_values = self.q_network(state_tensor)
                return q_values.max(1)[1].item()
        else:
            return random.randrange(self.action_size)

    def _safe_convert_to_tensor(self, data, expected_size, dtype=np.float32):
        """
        Safely convert data to tensor with proper shape handling
        
        Args:
            data: Input data (can be list, numpy array, scalar, etc.)
            expected_size: Expected size for each element
            dtype: Data type for numpy conversion
            
        Returns:
            torch.Tensor: Properly shaped tensor
        """
        processed_data = []
        
        for i, item in enumerate(data):
            if isinstance(item, np.ndarray):
                arr = item.astype(dtype).flatten()
            elif isinstance(item, (list, tuple)):
                arr = np.array(item, dtype=dtype).flatten()
            else:
                arr = np.array([item], dtype=dtype).flatten()
            
            # Handle size mismatch
            if arr.size != expected_size:
                if arr.size < expected_size:
                    # Pad with zeros
                    arr = np.pad(arr, (0, expected_size - arr.size), mode='constant')
                else:
                    # Truncate to expected size
                    arr = arr[:expected_size]
            
            processed_data.append(arr)
        
        return torch.tensor(np.stack(processed_data), dtype=torch.float32).to(self.device)

    def _safe_extract_scalar(self, data, data_type="float"):
        """
        Safely extract a scalar value from various data types
        
        Args:
            data: Input data (scalar, numpy array, list, etc.)
            data_type: Target type ("float", "int", "bool")
            
        Returns:
            Scalar value of the specified type
        """
        try:
            if isinstance(data, (np.ndarray, list, tuple)):
                if hasattr(data, 'size') and data.size == 1:
                    # Single element numpy array
                    value = data.item()
                elif hasattr(data, 'size') and data.size > 1:
                    # Multi-element array - take first element or mean
                    if data_type == "float":
                        value = float(np.mean(data))  # Use mean for multi-element arrays
                    else:
                        value = data.flat[0]  # Take first element for int/bool
                elif len(data) > 0:
                    # Non-empty list/tuple
                    if data_type == "float":
                        value = float(np.mean(data)) if len(data) > 1 else float(data[0])
                    else:
                        value = data[0]
                else:
                    # Empty container
                    value = 0.0 if data_type == "float" else (0 if data_type == "int" else False)
            else:
                # Already a scalar
                value = data
            
            # Convert to target type
            if data_type == "float":
                return float(value)
            elif data_type == "int":
                return int(value)
            elif data_type == "bool":
                return bool(value)
            else:
                return value
                
        except (ValueError, TypeError, AttributeError) as e:
            logger.warning(f"Error converting {data} to {data_type}: {e}")
            # Return default values
            if data_type == "float":
                return 0.0
            elif data_type == "int":
                return 0
            elif data_type == "bool":
                return False
            else:
                return data

    def _optimize_model(self):
        """
        Optimize the neural network using experience replay
        """
        if len(self.memory) < self.config.algo_params["batch_size"]:
            return

        try:
            transitions = self.memory.sample(self.config.algo_params["batch_size"])
            batch = list(zip(*transitions))

            # Process states
            state_batch = self._safe_convert_to_tensor(batch[0], self.state_size)
            
            # Process actions - handle different action formats
            action_list = [self._safe_extract_scalar(action, "int") for action in batch[1]]
            action_batch = torch.LongTensor(action_list).to(self.device)
            
            # Process rewards - handle multi-element arrays properly
            reward_list = [self._safe_extract_scalar(reward, "float") for reward in batch[2]]
            reward_batch = torch.FloatTensor(reward_list).to(self.device)
            
            # Process next states
            next_state_batch = self._safe_convert_to_tensor(batch[3], self.state_size)
            
            # Process done flags
            done_list = [self._safe_extract_scalar(done, "bool") for done in batch[4]]
            done_batch = torch.BoolTensor(done_list).to(self.device)

            # Compute Q-values
            current_q_values = self.q_network(state_batch).gather(1, action_batch.unsqueeze(1))
            next_q_values = self.target_network(next_state_batch).max(1)[0].detach()
            target_q_values = reward_batch + (self.config.algo_params["gamma"] * next_q_values * ~done_batch)

            # Compute loss and update
            loss = F.mse_loss(current_q_values.squeeze(), target_q_values)

            self.optimizer.zero_grad()
            loss.backward()
            self.optimizer.step()
            
        except Exception as e:
            logger.error(f"Error in _optimize_model: {e}")
            logger.error(f"Batch shapes: states={len(batch[0])}, actions={len(batch[1])}, rewards={len(batch[2])}")
            if len(batch[2]) > 0:
                logger.error(f"First reward type: {type(batch[2][0])}, value: {batch[2][0]}")
            raise

    def _explore_RL(self, ba):
        """
        Run the RL exploration for the given application

        Args:
            ba (dict[str, dict]): The benchmark info and the application
        """
        try:
            params = self.config.algo_params
            logger.info(f"Starting RL exploration with {params['n_episodes']} episodes")
            
            # Check if we have valid parameters
            if not self.name_parameters or not self.size_parameters:
                logger.error("No parameters found in space. Check _parametrize_space()")
                return
            
            # Initialize with random configuration
            initial_config = {}
            for param_name, param_size in zip(self.name_parameters, self.size_parameters):
                initial_config[param_name] = random.randint(0, param_size - 1)
            
            logger.info(f"Initial config: {initial_config}")
            initial_state = self._state_to_vector(self._flat2conf(initial_config))
            logger.info(f"Initial state shape: {initial_state.shape}")
            
            for episode in range(params["n_episodes"]):
                try:
                    state = initial_state.copy()
                    total_reward = 0
                    episode_steps = 0
                    
                    logger.debug(f"Starting episode {episode + 1}")
                    
                    for step in range(params["max_steps_per_episode"]):
                        try:
                            # Select action
                            action = self._select_action(state)
                            logger.debug(f"Episode {episode+1}, Step {step+1}: Selected action {action}")
                            
                            # Convert action to configuration and get reward
                            flat_config = self._action_to_config(action)
                            logger.debug(f"Flat config: {flat_config}")
                            
                            # Get reward with error handling
                            try:
                                reward = self._get_reward(ba, **flat_config)
                                logger.debug(f"Reward: {reward}")
                            except Exception as e:
                                logger.warning(f"Error getting reward: {e}. Using penalty reward.")
                                reward = -1.0
                            
                            # Generate next state (modify current configuration slightly)
                            next_flat_config = flat_config.copy()
                            # Add some exploration by modifying one parameter
                            if random.random() < 0.3:  # 30% chance to modify
                                param_to_modify = random.choice(self.name_parameters)
                                param_size = self.size_parameters[self.name_parameters.index(param_to_modify)]
                                next_flat_config[param_to_modify] = random.randint(0, param_size - 1)
                            
                            next_state = self._state_to_vector(self._flat2conf(next_flat_config))
                            
                            # Check if episode is done (found good solution or max steps)
                            done = (step == params["max_steps_per_episode"] - 1) or (reward > 0.9)
                            
                            # Store transition in replay buffer
                            self.memory.push(state, action, reward, next_state, done)
                            
                            # Update state
                            state = next_state
                            total_reward += reward
                            episode_steps += 1
                            
                            # Track best configuration
                            if reward > self.best_score:
                                self.best_score = reward
                                self.best_config = flat_config.copy()
                                logger.info(f"New best score: {self.best_score:.4f}")
                            
                            # Optimize model (only after we have enough samples)
                            if len(self.memory) >= self.config.algo_params["batch_size"]:
                                try:
                                    self._optimize_model()
                                except Exception as e:
                                    logger.warning(f"Error optimizing model: {e}")
                            
                            # Update epsilon
                            if self.epsilon > params["epsilon_end"]:
                                self.epsilon *= params["epsilon_decay"]
                            
                            self.steps_done += 1
                            
                            # Update target network
                            if self.steps_done % params["target_update"] == 0:
                                self.target_network.load_state_dict(self.q_network.state_dict())
                                logger.debug(f"Updated target network at step {self.steps_done}")
                            
                            if done:
                                logger.debug(f"Episode {episode+1} finished early at step {step+1}")
                                break
                                
                        except Exception as e:
                            logger.error(f"Error in episode {episode+1}, step {step+1}: {e}")
                            # Continue to next step instead of crashing
                            continue
                    
                    # Log episode summary
                    if episode % 10 == 0 or episode < 5:  # Log first 5 episodes and every 10th
                        logger.info(f"Episode {episode + 1}/{params['n_episodes']}: "
                                  f"Steps = {episode_steps}, "
                                  f"Total Reward = {total_reward:.4f}, "
                                  f"Best Score = {self.best_score:.4f}, "
                                  f"Epsilon = {self.epsilon:.4f}, "
                                  f"Memory Size = {len(self.memory)}")
                    
                except Exception as e:
                    logger.error(f"Error in episode {episode + 1}: {e}")
                    # Continue to next episode instead of stopping
                    continue

            logger.info(f"RL exploration completed. Final best score: {self.best_score:.4f}")
            
            # If the save option is on save the model
            if self.config.algo_params.get("save", False):
                try:
                    filename = ba["b"]["id"] + "_" + ba["a"]["id"] + "_" + ba["a"]["variant_names"][0] + "_" + self.config.algo_params["target"] + "_" + self.rl_id + ".pkl"
                    torch.save({
                        'q_network_state_dict': self.q_network.state_dict(),
                        'target_network_state_dict': self.target_network.state_dict(),
                        'optimizer_state_dict': self.optimizer.state_dict(),
                        'best_config': self.best_config,
                        'best_score': self.best_score
                    }, filename)
                    logger.info(f"Model saved to {filename}")
                except Exception as e:
                    logger.error(f"Error saving model: {e}")
                    
        except Exception as e:
            logger.error(f"Critical error in _explore_RL: {e}")
            logger.error(f"State size: {self.state_size}, Action size: {self.action_size}")
            logger.error(f"Parameters: {len(self.name_parameters)} params, sizes: {self.size_parameters}")
            raise

    def _explore(self):
        """
        Run the RL exploration
        """
        # Set to ensure consistent/deterministic executions
        seed_value = self.config.algo_params["seed_value"]
        os.environ['PYTHONHASHSEED'] = str(seed_value)
        np.random.seed(seed_value)
        random.seed(seed_value)
        torch.manual_seed(seed_value)
        if torch.cuda.is_available():
            torch.cuda.manual_seed(seed_value)

        # pre_bench env directory to be used when applying compiler settings
        # Can this be replaced by self._root_exec_dir ? -it works but not sure if correct way
        self.dir_pre_bench_hook = os.getcwd()
        # self.dir_pre_bench_hook = self._root_exec_dir
        
        # enable to transform vectors to configurations
        self._parametrize_space()

        for ba in BenchAppIter(self.config.benchmarks):
            self._explore_RL(ba)

        logger.info(f"RL exploration completed. Best score: {self.best_score:.4f}")
        logger.info(f"Best configuration: {self.best_config}")

        return
        
    def run(self, rl_params={}):
        """
        Run an exploration with given parameters if any

        Args:
            rl_params (optional dict[str, any]): parameter override to run the RL
        """
        if rl_params != {}:
            self.config.algo_params.update(rl_params)
        self._explore()