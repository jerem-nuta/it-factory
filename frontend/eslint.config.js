// Code quality of the pages (1.9), checked in CI: npm run lint
// app.js is one file on purpose: every page reads the same state S and the same helpers.
import js from '@eslint/js';
import globals from 'globals';

export default [
  { ignores: ['src/templates.js', 'node_modules/**', '../itfactory/static/**'] },
  js.configs.recommended,
  {
    files: ['**/*.js', '**/*.mjs'],
    languageOptions: { ecmaVersion: 2024, sourceType: 'module', globals: { ...globals.browser, ...globals.node } },
    rules: {
      'no-unused-vars': ['error', { args: 'none', caughtErrors: 'none', varsIgnorePattern: '^_' }],
      'no-empty': ['error', { allowEmptyCatch: true }], // a browser that refuses localStorage or a drag: nothing to do
      eqeqeq: ['error', 'smart'],
    },
  },
];
