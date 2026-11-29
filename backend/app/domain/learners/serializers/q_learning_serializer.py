"""LearnerSerializer for the q_learning family (S-6.17).

The Q table is the policy, and every scalar hyperparameter travels with it:
num_states decides whether a state index is legal and the rates decide how a
resumed learner would behave, so a restored learner that guessed them is not
the model that was fitted.
"""

from __future__ import annotations

from collections.abc import Mapping

import numpy

from app.constants.learners import LEARNER_KEY_Q_LEARNING
from app.domain.learners.learner_serializer import LearnerSerializer
from app.domain.learners.q_learning_learner import QLearningLearner

STATE_KEY_Q_TABLE = "q_table"
STATE_KEY_NUM_STATES = "num_states"
STATE_KEY_NUM_ACTIONS = "num_actions"
STATE_KEY_ALPHA = "alpha"
STATE_KEY_GAMMA = "gamma"
STATE_KEY_RANDOM_ACTION_RATE = "random_action_rate"
STATE_KEY_RANDOM_ACTION_DECAY_RATE = "random_action_decay_rate"
STATE_KEY_DYNA = "dyna"
STATE_KEY_TRAINING_EPOCHS = "training_epochs"
STATE_KEY_CONVERGENCE_TOLERANCE = "convergence_tolerance"


class QLearningSerializer(LearnerSerializer[QLearningLearner]):
    @property
    def learner_key(self) -> str:
        return LEARNER_KEY_Q_LEARNING

    def to_state(self, learner: QLearningLearner) -> dict[str, numpy.ndarray]:
        return {
            STATE_KEY_Q_TABLE: learner.fitted_q_table,
            STATE_KEY_NUM_STATES: numpy.asarray(learner.num_states),
            STATE_KEY_NUM_ACTIONS: numpy.asarray(learner.num_actions),
            STATE_KEY_ALPHA: numpy.asarray(learner.alpha),
            STATE_KEY_GAMMA: numpy.asarray(learner.gamma),
            STATE_KEY_RANDOM_ACTION_RATE: numpy.asarray(learner.random_action_rate),
            STATE_KEY_RANDOM_ACTION_DECAY_RATE: numpy.asarray(learner.random_action_decay_rate),
            STATE_KEY_DYNA: numpy.asarray(learner.dyna),
            STATE_KEY_TRAINING_EPOCHS: numpy.asarray(learner.training_epochs),
            STATE_KEY_CONVERGENCE_TOLERANCE: numpy.asarray(learner.convergence_tolerance),
        }

    def from_state(
        self, state: Mapping[str, numpy.ndarray], parameters: Mapping[str, object]
    ) -> QLearningLearner:
        del parameters  # every hyperparameter is carried by the stored state
        learner = QLearningLearner(
            num_states=int(state[STATE_KEY_NUM_STATES].item()),
            num_actions=int(state[STATE_KEY_NUM_ACTIONS].item()),
            alpha=float(state[STATE_KEY_ALPHA].item()),
            gamma=float(state[STATE_KEY_GAMMA].item()),
            random_action_rate=float(state[STATE_KEY_RANDOM_ACTION_RATE].item()),
            random_action_decay_rate=float(state[STATE_KEY_RANDOM_ACTION_DECAY_RATE].item()),
            dyna=int(state[STATE_KEY_DYNA].item()),
            training_epochs=int(state[STATE_KEY_TRAINING_EPOCHS].item()),
            convergence_tolerance=float(state[STATE_KEY_CONVERGENCE_TOLERANCE].item()),
        )
        learner.restore_q_table(state[STATE_KEY_Q_TABLE])
        return learner
