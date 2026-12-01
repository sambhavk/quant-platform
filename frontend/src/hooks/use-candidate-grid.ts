/**
 * The values a grid search will be asked to vary over (S-25.2 G-5).
 *
 * The method's own lists are the starting point, read from the catalog rather
 * than written here: a method that varies three names offers three fields, and
 * a method that varies nothing offers none. What the person types is held as
 * text until it parses, because a half-typed list is a list being typed and
 * not an error worth shouting about - the Start button is what waits for it to
 * be a number.
 *
 * The edits are dropped when the method changes. A leaf-size list means
 * nothing to a method that does not vary leaf size, and carrying it across
 * would send the server a grid it refuses.
 */
import { useEffect, useState } from 'react';
import type { SearchMethodOption } from './use-search-methods';

const VALUE_SEPARATORS = /[\s,]+/;
const NO_VALUES = 0;
const ONE_COMBINATION = 1;

export interface CandidateGridField {
  name: string;
  text: string;
  values: readonly number[];
  isValid: boolean;
}

export type CandidateGridBody = Record<string, number[]>;

const textOf = (values: readonly number[]): string => values.join(', ');

/**
 * Comma or space separated numbers. A list is valid once every token is a
 * finite number and at least one token is there, which is exactly what the
 * server accepts - so the button is enabled on the same rule the request is
 * judged by.
 */
const parseValues = (text: string): { values: number[]; isValid: boolean } => {
  const tokens = text.split(VALUE_SEPARATORS).filter((token) => token !== '');
  const values = tokens.map(Number);
  return {
    values,
    isValid: tokens.length > NO_VALUES && values.every((value) => Number.isFinite(value)),
  };
};

export const useCandidateGrid = (method: SearchMethodOption | undefined) => {
  const [edited, setEdited] = useState<Record<string, string>>({});
  const searchKey = method?.searchKey;
  const defaults = method?.candidateGrid ?? {};

  useEffect(() => {
    setEdited({});
  }, [searchKey]);

  const fields: readonly CandidateGridField[] = Object.entries(defaults).map(
    ([name, values]) => {
      const text = edited[name] ?? textOf(values);
      const parsed = parseValues(text);
      return { name, text, values: parsed.values, isValid: parsed.isValid };
    },
  );

  const isValid = fields.every((field) => field.isValid);
  const candidateCount = fields.reduce(
    (total, field) => total * field.values.length,
    ONE_COMBINATION,
  );

  /** What the start-search request carries, or nothing when there is no grid. */
  const body: CandidateGridBody | undefined =
    fields.length === NO_VALUES || !isValid
      ? undefined
      : Object.fromEntries(fields.map((field) => [field.name, [...field.values]]));

  return {
    fields,
    isEdited: Object.keys(edited).length > NO_VALUES,
    isValid,
    candidateCount,
    body,
    setField: (name: string, text: string) => {
      setEdited((current) => ({ ...current, [name]: text }));
    },
    resetToDefaults: () => {
      setEdited({});
    },
  };
};
