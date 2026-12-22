(() => {
  let toastTimer = null;

  function showToast(message) {
    const toast = document.getElementById('share-toast');
    if (!toast) return;
    toast.textContent = message;
    toast.style.opacity = '1';
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(() => {
      toast.style.opacity = '0';
    }, 1800);
  }

  async function copyText(text) {
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(text);
        return true;
      }
    } catch {
      // Fall through to the legacy copy path.
    }
    try {
      const field = document.createElement('textarea');
      field.value = text;
      field.setAttribute('readonly', '');
      field.style.position = 'fixed';
      field.style.opacity = '0';
      document.body.appendChild(field);
      field.select();
      const ok = document.execCommand('copy');
      field.remove();
      return ok;
    } catch {
      return false;
    }
  }

  async function sharePage() {
    const url = window.location.href;
    const title = document.title;
    const description = document.querySelector('meta[name="description"]')?.content || '';

    if (typeof navigator.share === 'function') {
      try {
        await navigator.share({ title, text: description, url });
        return;
      } catch (error) {
        if (error && error.name === 'AbortError') return;
      }
    }

    const copied = await copyText(url);
    showToast(copied ? 'Link copied' : 'Copy the URL from the address bar');
  }

  function initShareButtons() {
    document.querySelectorAll('[data-share-button]').forEach((button) => {
      if (button.dataset.shareReady === 'true') return;
      button.dataset.shareReady = 'true';
      button.addEventListener('click', () => {
        void sharePage();
      });
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initShareButtons);
  } else {
    initShareButtons();
  }
})();
