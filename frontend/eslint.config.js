// Code quality of the interface, checked in CI: npm run lint. The types are checked by npm run types (TypeScript 7), not here.
import js from '@eslint/js';
import globals from 'globals';
import tseslint from 'typescript-eslint';

export default tseslint.config(
  { ignores: ['node_modules/**', '../itfactory/static/**', 'src/core/answers.ts'] }, // answers.ts is written by tools/answers.py
  js.configs.recommended,
  ...tseslint.configs.recommended,
  {
    files: ['**/*.ts', '**/*.tsx', '**/*.mjs', '**/*.js'],
    languageOptions: { ecmaVersion: 2024, sourceType: 'module', globals: { ...globals.browser, ...globals.node } },
    rules: {
      'no-unused-vars': 'off',
      '@typescript-eslint/no-unused-vars': ['error', { args: 'none', caughtErrors: 'none', varsIgnorePattern: '^_' }],
      'no-empty': ['error', { allowEmptyCatch: true }], // a browser that refuses localStorage or a drag: nothing to do
      eqeqeq: ['error', 'smart'],
      // "any" and "!" are what the move from JavaScript left where a shape is not written yet. tools/any.mjs counts them: the number only goes down.
      '@typescript-eslint/no-explicit-any': 'off',
      '@typescript-eslint/no-non-null-assertion': 'off',
      '@typescript-eslint/no-unused-expressions': ['error', { allowShortCircuit: true, allowTernary: true }],
    },
  },
);
