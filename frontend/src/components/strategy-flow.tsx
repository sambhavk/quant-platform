/**
 * The one-line answer to "what state is this strategy in" (S-12.4, S-12.5).
 *
 * Both builders show the same three-step ribbon, so the step vocabulary lives
 * here: a screen says what each step means and this says how a step looks.
 */

import { COPY_BUILDER } from '@/constants/copy-builder';

const STEP_CLASS: Record<FlowStepState, string> = {
  done: 'step done',
  ready: 'step ready',
  blocked: 'step blocked',
};

const STEP_MARK: Record<FlowStepState, string> = {
  done: '✓',
  ready: '→',
  blocked: '×',
};

export type FlowStepState = 'done' | 'ready' | 'blocked';

/**
 * The glyph is decoration, so the state is also written out for a reader who
 * cannot see it: three steps otherwise read as three similar sentences.
 */
const STEP_STATE_LABEL: Record<FlowStepState, string> = {
  done: COPY_BUILDER.flow.stateDone,
  ready: COPY_BUILDER.flow.stateReady,
  blocked: COPY_BUILDER.flow.stateBlocked,
};

export interface FlowStep {
  state: FlowStepState;
  title: string;
  detail: string;
}

interface StrategyFlowProps {
  steps: readonly FlowStep[];
}

export const StrategyFlow = ({ steps }: StrategyFlowProps) => (
  <div className="flow">
    {steps.map((step) => (
      <div className={STEP_CLASS[step.state]} key={step.title}>
        <span className="mark" aria-hidden="true">
          {STEP_MARK[step.state]}
        </span>
        <span>
          <span className="visually-hidden">{STEP_STATE_LABEL[step.state]}</span>
          <b>{step.title}</b> {step.detail}
        </span>
      </div>
    ))}
  </div>
);
