/**
 * The rule tree and the config documents a builder posts (S-6.9, S-25.2 G-1).
 *
 * Hand-written because `config` is an untyped document in the OpenAPI schema:
 * the strategy kind owns its shape, and the backend validates the document
 * through that kind's own model. These types are this frontend's half of that
 * contract, so a builder cannot post a shape the kind would refuse.
 */
export type RuleOperator = 'and' | 'or' | 'not';

export interface ConditionNode {
  node_type: 'condition';
  column: string;
  operator: string;
  threshold: number;
}

export interface BooleanRuleNode {
  node_type: 'boolean';
  operator: RuleOperator;
  children: RuleTreeNode[];
}

export type RuleTreeNode = ConditionNode | BooleanRuleNode;

/**
 * An entry names a stored indicator configuration, never its own parameters:
 * an indicator has one configuration in force at a time and it lives in the
 * registry. Leaving the id out adopts whatever is active at save time, which
 * is the only thing the builders offer (decision D-B).
 */
export interface IndicatorSelection {
  indicator_key: string;
  column_name: string;
  indicator_config_id?: number;
}

export interface ManualRuleConfig {
  indicators: IndicatorSelection[];
  long_entry: RuleTreeNode;
  short_entry?: RuleTreeNode | null;
  exit_rule?: RuleTreeNode | null;
  allow_short: boolean;
}

/** A parameter the person set, as every parameterized owner takes them (D-6). */
export interface ParameterChoiceValue {
  mode: 'manual';
  value: number;
}

export type ParameterChoices = Record<string, ParameterChoiceValue>;

export interface MlLabelConfig {
  label_builder_key?: string;
  parameter_choices?: ParameterChoices;
}

export interface MlDiscretizationConfig {
  bin_count: number;
}

export interface MlStrategyConfig {
  indicators: IndicatorSelection[];
  learner_key: string;
  learner_parameter_choices?: ParameterChoices;
  label?: MlLabelConfig;
  discretization?: MlDiscretizationConfig | null;
  minimum_confidence?: number;
  minimum_holding_days?: number;
  allow_short: boolean;
}
