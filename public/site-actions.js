import { actionDefinitions } from './agent-data.js';

export function registerActions(actions) {
  for (const definition of actionDefinitions()) {
    actions.register(definition);
  }
}
