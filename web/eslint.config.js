import js from '@eslint/js';
import globals from 'globals';
import svelte from 'eslint-plugin-svelte';
import tseslint from 'typescript-eslint';

// Same ceilings as the Python side (scripts/CheckSizes.py): functions 80 lines, complexity 20,
// files 600 lines, components 400, tests 800.
const lineCount = { skipBlankLines: true, skipComments: true };
const sizeRules = {
  'max-lines-per-function': ['error', { max: 80, ...lineCount }],
  'max-lines': ['error', { max: 600, ...lineCount }],
  complexity: ['error', 20],
  'max-depth': ['error', 4],
};

export default tseslint.config(
  { ignores: ['node_modules/', 'test-results/', 'playwright-report/', 'eslint.config.js', 'svelte.config.js'] },
  js.configs.recommended,
  ...tseslint.configs.recommended,
  ...svelte.configs['flat/recommended'],
  {
    languageOptions: {
      globals: {
        ...globals.browser,
        ...globals.node,
        __APP_VERSION__: 'readonly',
      },
      parserOptions: {
        projectService: true,
        tsconfigRootDir: import.meta.dirname,
        extraFileExtensions: ['.svelte'],
      },
    },
    rules: {
      ...sizeRules,
      '@typescript-eslint/no-floating-promises': 'error',
      '@typescript-eslint/no-unused-vars': 'error',
      'no-unused-vars': 'off',
    },
  },
  {
    files: ['**/*.svelte', '**/*.svelte.ts'],
    languageOptions: {
      parserOptions: { parser: tseslint.parser },
    },
    rules: {
      'max-lines': ['error', { max: 400, ...lineCount }],
    },
  },
  {
    files: ['**/*.test.ts', 'e2e/**/*.ts'],
    rules: {
      'max-lines-per-function': 'off',
      'max-lines': ['error', { max: 800, ...lineCount }],
    },
  },
  {
    files: ['e2e/**/*.spec.ts'],
    rules: {
      'no-restricted-imports': ['error', {
        name: '@playwright/test',
        message: 'Import from e2e/test.ts, which gives every page the bundled font.',
      }],
    },
  },
  {
    // the service worker: plain JS served as-is, outside the TypeScript project
    files: ['public/**/*.js'],
    languageOptions: {
      globals: { ...globals.serviceworker },
      parserOptions: { ...tseslint.configs.disableTypeChecked.languageOptions.parserOptions },
    },
    rules: { ...tseslint.configs.disableTypeChecked.rules },
  },
);
