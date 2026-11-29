"""QLearningLearner (S-6.6.6), ported from the user's ML4T
`p7_qlearning_robot/qlearning_robot/QLearner.py`.

The Q update, the epsilon-greedy choice, the Dyna replay and the rar decay are
copied verbatim. Changed, and these are the only deviations (S-25.2):
`querysetstate` becomes `set_state` and `query` becomes `update`; the Learner
conformance layer (`add_evidence` over the discretized state series,
`query` greedy) is added; the Generator is injected (R-16) in place of the
`random` module; an out-of-range state index raises instead of indexing past
the table.
"""

from __future__ import annotations

import numpy

from app.constants.learners import (
    DEFAULT_ALPHA,
    DEFAULT_CONVERGENCE_TOLERANCE,
    DEFAULT_DYNA,
    DEFAULT_GAMMA,
    DEFAULT_NUM_ACTIONS,
    DEFAULT_NUM_STATES,
    DEFAULT_RANDOM_ACTION_DECAY_RATE,
    DEFAULT_RANDOM_ACTION_RATE,
    GREEDY_RANDOM_ACTION_RATE,
    LEARNER_KEY_Q_LEARNING,
    Q_LEARNING_TRAINING_EPOCHS,
)
from app.constants.simulation import ACTION_TO_POSITION
from app.exceptions.invalid_state_index_error import InvalidStateIndexError
from app.exceptions.untrained_learner_error import UntrainedLearnerError

Experience = tuple[int, int, int, float]


class QLearningLearner:
    def __init__(
        self,
        num_states: int = DEFAULT_NUM_STATES,
        num_actions: int = DEFAULT_NUM_ACTIONS,
        alpha: float = DEFAULT_ALPHA,
        gamma: float = DEFAULT_GAMMA,
        random_action_rate: float = DEFAULT_RANDOM_ACTION_RATE,
        random_action_decay_rate: float = DEFAULT_RANDOM_ACTION_DECAY_RATE,
        dyna: int = DEFAULT_DYNA,
        training_epochs: int = Q_LEARNING_TRAINING_EPOCHS,
        convergence_tolerance: float = DEFAULT_CONVERGENCE_TOLERANCE,
        random_state: numpy.random.Generator | None = None,
        verbose: bool = False,
    ) -> None:
        self.num_states = num_states
        self.num_actions = num_actions
        self.alpha = alpha
        self.gamma = gamma
        self.random_action_rate = random_action_rate
        self.random_action_decay_rate = random_action_decay_rate
        self.dyna = dyna
        self.training_epochs = training_epochs
        self.convergence_tolerance = convergence_tolerance
        self.verbose = verbose
        self.random_state = random_state if random_state is not None else numpy.random.default_rng()
        self.q_table = numpy.zeros((num_states, num_actions))
        self._state = 0
        self._action = 0
        self._experiences: list[Experience] = []
        self._is_trained = False

    def set_state(self, state: int) -> int:
        """Moves to a state and returns an action without touching the Q
        table."""
        self._require_valid_state(state)
        next_action = self._choose_action(state)
        self._state = state
        self._action = next_action
        return next_action

    def update(self, next_state: int, reward: float) -> int:
        """Applies the Q update for the last transition and returns the next
        action."""
        self._require_valid_state(next_state)
        self._update_q_table(self._state, self._action, next_state, reward)
        if self.dyna > 0:
            self._experiences.append((self._state, self._action, next_state, reward))
            self._replay_experiences()
        next_action = self._choose_action(next_state)
        self._state = next_state
        self._action = next_action
        self.random_action_rate *= self.random_action_decay_rate
        return next_action

    def add_evidence(self, data_x: numpy.ndarray, data_y: numpy.ndarray) -> None:
        """Trains over a discretized state series (S-6.7.2) and its per-bar
        rewards, one pass per epoch, stopping once the Q table settles."""
        states = self._extract_states(data_x)
        rewards = numpy.asarray(data_y, dtype=float).ravel()
        for _ in range(self.training_epochs):
            previous_q_table = self.q_table.copy()
            self._run_training_epoch(states, rewards)
            if float(numpy.abs(self.q_table - previous_q_table).mean()) < (
                self.convergence_tolerance
            ):
                break
        self._is_trained = True

    def _run_training_epoch(self, states: numpy.ndarray, rewards: numpy.ndarray) -> None:
        """One pass over the series. The reward credited to a transition is the
        bar's reward scaled by the position the chosen action takes, which is
        what makes one action at a state better than another (S-6.6.6)."""
        self.set_state(int(states[0]))
        for bar_index in range(1, states.size):
            held_position = ACTION_TO_POSITION[self._action]
            self.update(int(states[bar_index]), held_position * float(rewards[bar_index]))

    def query(self, points: numpy.ndarray) -> numpy.ndarray:
        """Returns the greedy target position per bar. Exploration is off, so a
        trained model is deterministic (R-16)."""
        if not self._is_trained:
            raise UntrainedLearnerError(details={"learner": LEARNER_KEY_Q_LEARNING})
        self.random_action_rate = GREEDY_RANDOM_ACTION_RATE
        states = self._extract_states(points)
        return numpy.array(
            [ACTION_TO_POSITION[int(numpy.argmax(self.q_table[state]))] for state in states],
            dtype=float,
        )

    @property
    def fitted_q_table(self) -> numpy.ndarray:
        """The fitted state a LearnerSerializer persists (S-6.17)."""
        if not self._is_trained:
            raise UntrainedLearnerError(details={"learner": LEARNER_KEY_Q_LEARNING})
        return self.q_table

    def restore_q_table(self, q_table: numpy.ndarray) -> None:
        """Reinstates a trained table a LearnerSerializer read back (S-6.17)."""
        self.q_table = numpy.asarray(q_table, dtype=float)
        self._is_trained = True

    def _extract_states(self, points: numpy.ndarray) -> numpy.ndarray:
        states = numpy.asarray(points).ravel().astype(int)
        for state in states:
            self._require_valid_state(int(state))
        return states

    def _require_valid_state(self, state: int) -> None:
        if state < 0 or state >= self.num_states:
            raise InvalidStateIndexError(
                details={
                    "learner": LEARNER_KEY_Q_LEARNING,
                    "state": int(state),
                    "num_states": self.num_states,
                }
            )

    def _choose_action(self, state: int) -> int:
        if self.random_state.random() < self.random_action_rate:
            return int(self.random_state.integers(self.num_actions))
        return int(numpy.argmax(self.q_table[state]))

    def _update_q_table(self, state: int, action: int, next_state: int, reward: float) -> None:
        previous_value = self.q_table[state, action]
        target = reward + self.gamma * self.q_table[next_state].max()
        self.q_table[state, action] = (1 - self.alpha) * previous_value + self.alpha * target

    def _replay_experiences(self) -> None:
        for _ in range(self.dyna):
            sampled_index = int(self.random_state.integers(len(self._experiences)))
            self._update_q_table(*self._experiences[sampled_index])
