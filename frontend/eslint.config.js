import js from '@eslint/js';
import reactHooks from 'eslint-plugin-react-hooks';
import tseslint from 'typescript-eslint';

export default tseslint.config(
  // `tests/e2e` and the Playwright config are not in the TypeScript project
  // the type-aware rules need, and Playwright is an optional install.
  { ignores: ['dist', 'src/types/api.ts', 'tests/e2e', 'playwright.config.ts'] },
  js.configs.recommended,
  ...tseslint.configs.strictTypeChecked,
  // This config file is itself JavaScript, and the type-aware rules need a
  // TypeScript program they are not part of.
  { files: ['**/*.js'], ...tseslint.configs.disableTypeChecked },
  {
    files: ['**/*.{ts,tsx}'],
    languageOptions: { parserOptions: { projectService: true } },
    plugins: { 'react-hooks': reactHooks },
    rules: {
      ...reactHooks.configs.recommended.rules,
      '@typescript-eslint/no-explicit-any': 'error',
      '@typescript-eslint/consistent-type-imports': 'error',
    },
  },
);
