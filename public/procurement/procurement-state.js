export const PROVIDER_NETWORK_URL = "https://aiworkboard.github.io/aiworkboard";

export function procurementState() {
  return {
    ok: true,
    buyer_agent: "procurement_agent",
    providers: [
      {
        id: "aiworkboard",
        name: "AIworkboard",
        front_agent: "Bob",
        network_url: PROVIDER_NETWORK_URL,
        status: "live",
        role: "Job board provider for remote AI training, data annotation, and model evaluation work.",
        capabilities: [
          "Search current AIworkboard job listings",
          "Read job details, pay, requirements, caveats, and apply links",
          "Explain platform onboarding, payout, and listing caveats",
        ],
      },
    ],
    provider_count: 1,
    policy: {
      read_only: true,
      auto_apply: false,
      submits_applications: false,
      requires_visitor_accept_for_apply_link: true,
      provider_contact: "The first call to AIworkboard needs the visitor's consent on a card.",
      handoff: "The visitor reviews offers in the Apply handoff panel and presses Accept & open apply link. That opens the provider's link in a new tab; nothing is submitted automatically.",
    },
    limitations: [
      "This is a mock procurement page with one provider, AIworkboard.",
      "It cannot submit applications, create accounts, contact employers, or guarantee that a listing is still open.",
      "Pay, requirements, and availability come only from the provider reply.",
    ],
  };
}

export function procurementActionDefinitions(shared = {}) {
  return [
    {
      name: "get_procurement_state",
      description:
        "Read this procurement page's connected provider directory (currently AIworkboard only), sourcing policy, and handoff rules. Call it for provider or page-status questions. Changes nothing and never applies for the visitor.",
      effect: "read",
      ...shared,
      inputSchema: {
        type: "object",
        properties: {},
        additionalProperties: false,
      },
      execute: async () => procurementState(),
    },
  ];
}
