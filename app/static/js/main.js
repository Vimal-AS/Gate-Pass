(() => {
  const getCsrfToken = () => {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute('content') : '';
  };

  window.SmartGate = window.SmartGate || {};
  window.SmartGate.getCsrfToken = getCsrfToken;

  window.SmartGate.showToast = (message, category = 'info') => {
    const stack = document.getElementById('toastStack');
    if (!stack) return;

    const toast = document.createElement('div');
    toast.className = `toast toast--${category}`;
    toast.setAttribute('role', 'status');

    const body = document.createElement('div');
    body.style.fontSize = '0.88rem';
    body.style.lineHeight = '1.45';
    body.textContent = message;

    const closeBtn = document.createElement('button');
    closeBtn.type = 'button';
    closeBtn.className = 'btn btn--ghost btn--sm';
    closeBtn.style.minHeight = '28px';
    closeBtn.style.padding = '0 8px';
    closeBtn.setAttribute('aria-label', 'Dismiss message');
    closeBtn.textContent = '×';
    closeBtn.addEventListener('click', () => toast.remove());

    toast.appendChild(body);
    toast.appendChild(closeBtn);
    stack.appendChild(toast);

    setTimeout(() => {
      if (toast.parentNode) {
        toast.style.opacity = '0';
        toast.style.transform = 'translate3d(20px, 0, 0)';
        toast.style.transition = 'opacity 220ms ease, transform 220ms ease';
        setTimeout(() => toast.remove(), 230);
      }
    }, 5000);
  };

  const syncThemeIcons = (theme) => {
    const sun = document.querySelector('.theme-icon-sun');
    const moon = document.querySelector('.theme-icon-moon');
    if (!sun || !moon) return;
    if (theme === 'dark') {
      sun.style.display = 'inline-block';
      moon.style.display = 'none';
    } else {
      sun.style.display = 'none';
      moon.style.display = 'inline-block';
    }
  };

  document.addEventListener('DOMContentLoaded', () => {
    if (window.lucide && typeof window.lucide.createIcons === 'function') {
      window.lucide.createIcons();
    }

    const currentTheme = document.documentElement.getAttribute('data-theme') || 'dark';
    syncThemeIcons(currentTheme);

    const themeBtn = document.getElementById('themeToggle');
    if (themeBtn) {
      themeBtn.addEventListener('click', () => {
        const active = document.documentElement.getAttribute('data-theme') || 'dark';
        const next = active === 'dark' ? 'light' : 'dark';
        document.documentElement.setAttribute('data-theme', next);
        try {
          localStorage.setItem('smartgate-theme', next);
        } catch (err) {}
        syncThemeIcons(next);
      });
    }

    const mobileBtn = document.getElementById('mobileMenuToggle');
    const mobilePanel = document.getElementById('mobileNavPanel');
    if (mobileBtn && mobilePanel) {
      mobileBtn.addEventListener('click', () => {
        const isOpen = mobilePanel.classList.toggle('is-open');
        mobileBtn.setAttribute('aria-expanded', String(isOpen));
      });
    }

    document.querySelectorAll('[data-dismiss-toast]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const toast = btn.closest('.toast');
        if (toast) toast.remove();
      });
    });

    document.querySelectorAll('#toastStack .toast').forEach((toast) => {
      setTimeout(() => {
        if (toast.parentNode) toast.remove();
      }, 6000);
    });
  });
})();
