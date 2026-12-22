import { procurementActionDefinitions } from "../procurement-state.js";

export function registerActions(actions) {
  for (const definition of procurementActionDefinitions({ availability: "bridge", callerOrigins: ["*"] })) {
    actions.register(definition);
  }
}
