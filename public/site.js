export class AssistantMount {
  static GREETING =
    "Hi, I'm Bob. I can search AIworkboard's current remote AI training and data annotation jobs, compare listings, and give you each platform's apply link. I can't apply for you.";

  static DIALOGS = {};

  static engine = null;

  static async start() {
    const status = document.querySelector('#assistant-status');
    const siteBase = new URL('./', import.meta.url).href;
    try {
      const { boot } = await import('./runtime/index.js');
      const booted = await boot('#agent-app', {
        originUrl: siteBase,
        sandboxWorkerUrl: new URL('runtime/sandbox-worker.js', siteBase).href,
      });
      AssistantMount.engine = booted.engine;
      const needsKey = AssistantMount.needsKey(booted.engine);
      status.textContent = needsKey
        ? "Bob needs an AI provider key. Add one in AI model settings, or use this site's default inference."
        : 'Bob is connected to AIworkboard.';
      if (!needsKey) {
        AssistantMount.greet();
      }
      return booted.engine;
    } catch (error) {
      status.textContent = 'Bob could not load right now. You can still browse and filter jobs on AIworkboard.';
      console.error('Bob startup failed', error);
      return null;
    }
  }

  static needsKey(engine) {
    return (
      !engine.mockLLM &&
      !engine.publisherFundedLLM &&
      (!engine.byokKey || engine.byokKey === 'demo')
    );
  }

  static greet() {
    const first = document.querySelector('#ns-msgs .ns-msg.bot');
    if (first) {
      first.textContent = AssistantMount.GREETING;
    }
  }
}

if (typeof window !== 'undefined') {
  await AssistantMount.start();
}
