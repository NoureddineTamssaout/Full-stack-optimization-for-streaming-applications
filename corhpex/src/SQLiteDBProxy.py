#-----------------------------------------------------------------------------
# Copyright 2025 IFPEN (www.ifpenergiesnouvelles.com) Inria (inria.fr)
# See the top-level LICENSE file for details.
#-----------------------------------------------------------------------------

import sqlite3
from functools import reduce
import json
import pickle
import logging
logger = logging.getLogger(__name__)

class SQLiteDBProxy:
    def __init__(self, db_file):
        """
        Initialize connection to database and database tables if they don't already exist

        Args:
            db_file (str): The path to the database file to use
        """

        self.db_file = db_file
        # Create connection and cursor
        self.__connection = sqlite3.connect(db_file)
        self.__cursor = self.__connection.cursor()

        # Register converters for lists
        # sqlite3.register_adapter(list, adapt_list)
        # sqlite3.register_converter("list", convert_list)

        try:
            tables = self.__cursor.execute("SELECT name FROM sqlite_master").fetchall()
            tables = [item[0] for item in tables]
            if "experiments" not in tables:
                self.__cursor.execute("CREATE TABLE experiments(name TEXT, configuration BLOB, state BLOB)")
                self.__connection.commit()
            if "metrics" not in tables:
                self.__cursor.execute("CREATE TABLE metrics(app_id TEXT, config_id TEXT, metrics BLOB)")
                self.__connection.commit()

        except sqlite3.Error as e:
            logger.error(e)

    def add_experiment(self, configuration):
        """
        Add an experiment to the database

        Args:
            configuration: a Configuration object
        """
        try:
            row_exist = self.__cursor.execute("SELECT rowid FROM experiments WHERE name=?", (configuration.name,))
            rowid = row_exist.fetchone()
            if rowid is None:
                self.__cursor.execute("INSERT INTO experiments (name, configuration, state) VALUES(?,?,?)", (configuration.name, pickle.dumps(configuration), pickle.dumps(None)))
                self.__connection.commit()
            else:
                print("An experiment with name '" + configuration.name + "' already exists ! Change the name of the experiment to add it.")
        except sqlite3.Error as e:
            logger.error(e)


    # TODO figure out how I handle checkpointing for different algos
    # The state field is meant for that
    # Idea:
    # 1. register an experiment (the whole config gets in the db) if the name is already used be conservative unless a force argument is used
    # 2. run the experiment by name if there is a checkpoint use it

    def replace_app_config_metric(self, app_id, config_id, metrics):
        """
        Insert a metric entry for an app with a configuration
        Overwrite the entry if it already exits

        Args:
            app_id (str): The application identifier of the metrics to insert
            config_id (str): The configuration identifier of the metrics to insert
            metrics (dict): The metrics to insert

        Returns:
            The id of the inserted row
        """
        rowid = None
        try:
            row_exist = self.__cursor.execute("SELECT rowid FROM metrics WHERE app_id=? AND config_id=?", (app_id, config_id))
            rowid = row_exist.fetchone()
            if rowid is None:
                self.__cursor.execute("INSERT INTO metrics (app_id, config_id, metrics) VALUES(?,?,jsonb(?))", (app_id, config_id, json.dumps(metrics)))
                rowid = self.__cursor.lastrowid
                self.__connection.commit()
            else:
                rowid = rowid[0]
                # If the row already exists overwrite it (should only happen if the metrics are None)
                self.__cursor.execute("UPDATE metrics SET metrics = jsonb_replace(metrics, '$', ?) WHERE rowid=?", (json.dumps(metrics), rowid))
                self.__connection.commit()
        except sqlite3.Error as e:
            logger.error(e)

        return rowid

    def add_app_config_metrics(self, app_id, config_id, metrics):
        """
        Insert metrics in an existing entry of an app with a configuration
        Create the entry if it doesn't exist

        Args:
            app_id (str): The application identifier of the metrics to retrive
            config_id (str): The configuration identifier of the metrics to retrive

        Returns:
            The metrics dictionnary of the requested app and configuration or None if it does not exists

        """
        try:
            row_exist = self.__cursor.execute("SELECT rowid FROM metrics WHERE app_id=? AND config_id=?", (app_id, config_id))
            rowid = row_exist.fetchone()
            if rowid is None:
                rowid = self.add_empty_app_config_metric(app_id, config_id)
            else:
                rowid = rowid[0]
            # for k,v in metrics.items():
                # request = "UPDATE metrics SET metrics = jsonb_insert(metrics, '$', ?) WHERE rowid=?"
                # self.__cursor.execute(request, (json.dumps({k: v}), rowid))
            ms = self.__cursor.execute("SELECT json_extract(metrics, '$') FROM metrics WHERE rowid=?", (rowid,))
            m = ms.fetchone()
            if m:
                m = json.loads(m[0])
            m = {**m, ** metrics}
            self.__cursor.execute("UPDATE metrics SET metrics = jsonb_replace(metrics, '$', ?) WHERE rowid=?", (json.dumps(m), rowid))
            self.__connection.commit()
        except sqlite3.Error as e:
            logger.error(e)
        return metrics



    def add_empty_app_config_metric(self, app_id, config_id):
        """
        Insert an empty metric entry for an app with a configuration
        If the entry already exists do nothing

        Args:
            app_id (str): The application identifier of the metrics to insert
            config_id (str): The configuration identifier of the metrics to insert

        Returns:
            The id of the inserted row
        """
        rowid = None
        try:
            row_exist = self.__cursor.execute("SELECT rowid FROM metrics WHERE app_id=? AND config_id=?", (app_id, config_id))
            rowid = row_exist.fetchone()
            if rowid is None:
                self.__cursor.execute("INSERT INTO metrics (app_id, config_id, metrics) VALUES(?,?,jsonb(?))", (app_id, config_id, json.dumps(dict())))
                rowid = self.__cursor.lastrowid
                self.__connection.commit()
            else:
                rowid = rowid[0]
        except sqlite3.Error as e:
            logger.error(e)

        return rowid

    def get_rowid_metrics(self, rowid):
        """
        Get all the metrics from a rowid

        Args:
            rowid (int): the index of the row to retrieve in the table

        Returns:
            The metrics dictionnary of the requested row or None if it does not exists
        """
        metrics = None
        try:
            result = self.__cursor.execute("SELECT json_extract(metrics, '$') FROM metrics WHERE rowid=?", (rowid,))
            metrics = result.fetchone()
            if metrics:
                metrics = metrics[0]
        except sqlite3.Error as e:
            logger.error(e)
        return metrics

    def get_app_config_metrics(self, app_id, config_id):
        """
        Get all the metrics of an app with a configuration

        Args:
            app_id (str): The application identifier of the metrics to retrive
            config_id (str): The configuration identifier of the metrics to retrive

        Returns:
            The metrics dictionnary of the requested app and configuration or None if it does not exists
        """
        metrics = None
        try:
            result = self.__cursor.execute("SELECT json_extract(metrics, '$') FROM metrics WHERE app_id=? AND config_id=?", (app_id, config_id))
            metrics = result.fetchone()
            if metrics:
                metrics = json.loads(metrics[0])
        except sqlite3.Error as e:
            logger.error(e)
        return metrics

    def get_all_app_metrics(self, app_id):
        """
        Get all the metrics of an app

        Args:
            app_id (str): The application identifier of the metrics to retrive

        Returns:
            A dictionnary where keys are the configuration ids and values are metrics dictionnaries or None if the app is not in the DB
        """
        metrics = None
        try:
            result = self.__cursor.execute("SELECT config_id, json_extract(metrics, '$') FROM metrics WHERE app_id=?", (app_id,))
            metrics = result.fetchall()
            if metrics:
                metrics = dict(metrics)
                for k in metrics:
                   metrics[k] = json.loads(metrics[k])

        except sqlite3.Error as e:
            logger.error(e)
        return metrics

    def get_all_metrics(self):
        """
        Get all the metrics in the DB

        Returns:
            A list of tuples of application ids, configuration ids and metrics dictionnary or None if no metrics exist in the DB
            This includes the metrics entries with empty metrics
        """
        metrics = None
        try:
            result = self.__cursor.execute("SELECT app_id, config_id, json_extract(metrics, '$') FROM metrics")
            metrics = result.fetchall()
            if metrics:
                metrics = [(m[0], m[1], json.loads(m[2])) for m in metrics]

        except sqlite3.Error as e:
            logger.error(e)
        return metrics

    def get_empty_metrics(self):
        """
        Get the pairs of application and configuration ids for which the metric entry exist but is empty

        Returns:
            A list of pairs of application ids and configuration ids or None if no empty metrics exist in the DB
        """
        metrics = None
        try:
            result = self.__cursor.execute("SELECT app_id, config_id FROM metrics WHERE json_extract(metrics, '$')=?", (json.dumps(dict()),))
            metrics = result.fetchall()

        except sqlite3.Error as e:
            logger.error(e)
        return metrics

    def get_metrics_by_ids(self, ids):
        """
        Get all the metrics in the DB with ids in the given list

        Args:
            ids (list(int)): The list of ids to retrive

        Returns:
            A list of tuples of application ids, configuration ids and metrics dictionnary or None if metrics with ids where found in the DB
            This includes the metrics entries with empty metrics.
            If the number of metrics is different from the number of ids provided then log an error
        """
        metrics = None
        try:
            result = self.__cursor.execute("SELECT app_id, config_id, json_extract(metrics, '$') FROM metrics WHERE rowid IN (SELECT value FROM json_each(?))", (json.dumps(ids),))
            metrics = result.fetchall()
            if len(metrics) != len(ids):
                logger.error("Some ids were not found in the database: " + str(len(ids)) + " rows where requested but " + str(len(metrics)) + " where found.")

        except sqlite3.Error as e:
            logger.error(e)
        return metrics

    def get_single_app_config_metrics(self, app_id, config_id, metric):
        """
        Get one metric of an app with a configuration

        Args:
            app_id (str): The application identifier of the metrics to retrive
            config_id (str): The configuration identifier of the metrics to retrive

        Returns:
            The metrics dictionnary of the requested app and configuration or None if it does not exists
        """
        metrics = None
        try:
            result = self.__cursor.execute("SELECT json_extract(metrics, '$.?') FROM metrics WHERE app_id=? AND config_id=?", (metric, app_id, config_id))
            metrics = result.fetchone()
            if metrics:
                metrics = metrics[0]
        except sqlite3.Error as e:
            logger.error(e)
        return metrics

    def get_experiments(self):
        """
        Get  the list of experiments from the database

        Returns:
            The list of experiment names in the database
        """
        experiments = None
        try:
            result = self.__cursor.execute("SELECT name FROM experiments")
            experiments = result.fetchall()
            if experiments:
                experiments = [item[0] for item in experiments]
        except sqlite3.Error as e:
            logger.error(e)
        return experiments

    def get_experiment_config(self, name):
        """
        Get the configuration of the experiment with given name

        Args:
            name (str): The name of the experiment to retrive

        Returns:
            The Configuration of the requested experiment.
        """
        config = None
        try:
            result = self.__cursor.execute("SELECT configuration FROM experiments WHERE name=?", (name,))
            config = result.fetchone()
            if config:
                config = pickle.loads(config[0])
        except sqlite3.Error as e:
            logger.error(e)
        return config

# def adapt_list(l):
#     l_text = reduce(lambda x: f"{x},", l)
#     return l_text.rstrip(";")

# def convert_list(l):
#     return list(map(float, l.split(b",")))
