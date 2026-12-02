/** @type {import("stylelint").Config} */
const config = {
  extends: ["stylelint-config-standard"],
  rules: {
    "selector-max-id": 0,
    "selector-max-compound-selectors": 2,
    // Properties are grouped by meaning (position, size, colour) with blank lines between groups.
    "declaration-empty-line-before": null,
    "custom-property-empty-line-before": null,
    // CSS Modules are read from TypeScript as `styles.sceneLayer`, so classes are camelCase.
    "selector-class-pattern": [
      "^[a-z][a-zA-Z0-9]*$",
      { message: "Класс CSS Modules пишется в camelCase: sceneLayer" },
    ],
    "keyframes-name-pattern": "^[a-z][a-zA-Z0-9]*$",
  },
};

export default config;
