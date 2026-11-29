"""Every schema column that stores a plugin key (S-15.4, S-24.0).

A plugin column carries no database `CHECK`, because one there would make
"add an implementation" require a migration. The key space is therefore owned
by a registry in the service layer, and this enumeration is the vocabulary the
reader of those columns and the owner of those registries share: one member
per column, so neither side can name a column the other does not know.

The value is `table.column` because the owner of an unregistered key needs to
know which rows to look at, and a single readable string carries that without
a second field to keep in step.
"""

from __future__ import annotations

from enum import StrEnum


class PluginKeyLocation(StrEnum):
    SYMBOL_VENDOR_KEY = "symbols.vendor_key"
    DAILY_BAR_VENDOR_KEY = "daily_bars.vendor_key"
    BACKTEST_RUN_COST_MODEL_KEY = "backtest_runs.cost_model_key"
    BACKTEST_RUN_IMPACT_MODEL_KEY = "backtest_runs.impact_model_key"
    BACKTEST_RUN_POSITION_SIZER_KEY = "backtest_runs.position_sizer_key"
    BACKTEST_RUN_BENCHMARK_POLICY_KEY = "backtest_runs.benchmark_policy_key"
    BACKTEST_RUN_TIMEFRAME = "backtest_runs.timeframe"
    TRAINED_MODEL_LEARNER_KEY = "trained_models.learner_key"
    SEARCH_RUN_LEARNER_KEY = "hyperparameter_search_runs.learner_key"
    SEARCH_RUN_SEARCH_KEY = "hyperparameter_search_runs.search_key"
    SEARCH_RUN_OBJECTIVE_KEY = "hyperparameter_search_runs.objective_key"
    JOB_TYPE = "jobs.job_type"
