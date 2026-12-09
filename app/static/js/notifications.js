(() => {
  const POLL_INTERVAL_MS = 10000;
  let lastUnreadCount = null;

  const getCsrfToken = () =>
    (window.SmartGate && window.SmartGate.getCsrfToken && window.SmartGate.getCsrfToken()) || '';

  const updateBadge = (count) => {
    const badge = document.getElementById('notifBadge');
    const bellBtn = document.getElementById('notifBellBtn');
    if (!badge) return;

    badge.textContent = String(count);
    badge.classList.toggle('is-hidden', count <= 0);

    if (lastUnreadCount !== null && count > lastUnreadCount && bellBtn) {
      bellBtn.classList.remove('bell-ringing');
      void bellBtn.offsetWidth;
      bellBtn.classList.add('bell-ringing');
      if (window.SmartGate && window.SmartGate.showToast) {
        window.SmartGate.showToast('You have a new gate pass notification.', 'info');
      }
    }
    lastUnreadCount = count;
  };

  const renderDropdownItems = (items) => {
    const list = document.getElementById('notifList');
    if (!list) return;
    list.innerHTML = '';

    if (!items.length) {
      const empty = document.createElement('div');
      empty.style.padding = '20px';
      empty.style.textAlign = 'center';
      empty.style.color = 'var(--text-muted)';
      empty.style.fontSize = '0.85rem';
      empty.textContent = 'No notifications yet.';
      list.appendChild(empty);
      return;
    }

    items.forEach((n) => {
      const row = document.createElement('div');
      row.className = `notif-item ${n.is_read ? '' : 'is-unread'}`;

      const head = document.createElement('div');
      head.style.display = 'flex';
      head.style.justifyContent = 'space-between';
      head.style.gap = '8px';

      const title = document.createElement('strong');
      title.style.fontSize = '0.84rem';
      title.textContent = n.title;

      const time = document.createElement('span');
      time.style.fontSize = '0.72rem';
      time.style.color = 'var(--text-muted)';
      time.textContent = n.created_at;

      head.appendChild(title);
      head.appendChild(time);

      const msg = document.createElement('div');
      msg.style.fontSize = '0.8rem';
      msg.style.color = 'var(--text-secondary)';
      msg.textContent = n.message;

      row.appendChild(head);
      row.appendChild(msg);

      row.addEventListener('click', async () => {
        await markOneRead(n.id);
        if (n.link) {
          window.location.href = n.link;
        }
      });

      list.appendChild(row);
    });
  };

  const fetchNotifications = async () => {
    try {
      const res = await fetch('/api/notifications?limit=12', {
        headers: { Accept: 'application/json' },
        credentials: 'same-origin',
      });
      if (!res.ok) return;
      const data = await res.json();
      updateBadge(data.unread_count || 0);
      renderDropdownItems(data.notifications || []);
    } catch (err) {
      // Ignore transient network drops during polling
    }
  };

  const markOneRead = async (id) => {
    try {
      const res = await fetch(`/api/notifications/${id}/read`, {
        method: 'POST',
        headers: {
          'X-CSRFToken': getCsrfToken(),
          Accept: 'application/json',
        },
        credentials: 'same-origin',
      });
      if (res.ok) {
        const data = await res.json();
        updateBadge(data.unread_count || 0);
      }
    } catch (err) {}
  };

  const markAllRead = async () => {
    try {
      const res = await fetch('/api/notifications/read-all', {
        method: 'POST',
        headers: {
          'X-CSRFToken': getCsrfToken(),
          Accept: 'application/json',
        },
        credentials: 'same-origin',
      });
      if (res.ok) {
        updateBadge(0);
        await fetchNotifications();
      }
    } catch (err) {}
  };

  document.addEventListener('DOMContentLoaded', () => {
    const bellBtn = document.getElementById('notifBellBtn');
    const dropdown = document.getElementById('notifDropdown');
    const wrapper = document.getElementById('notifWrapper');
    const markAllBtn = document.getElementById('markAllReadBtn');
    const pageMarkAllBtn = document.getElementById('pageMarkAllReadBtn');

    if (bellBtn && dropdown) {
      bellBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        const isOpen = dropdown.classList.toggle('is-open');
        bellBtn.setAttribute('aria-expanded', String(isOpen));
        if (isOpen) fetchNotifications();
      });

      document.addEventListener('click', (e) => {
        if (wrapper && !wrapper.contains(e.target)) {
          dropdown.classList.remove('is-open');
          bellBtn.setAttribute('aria-expanded', 'false');
        }
      });

      document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && dropdown.classList.contains('is-open')) {
          dropdown.classList.remove('is-open');
          bellBtn.setAttribute('aria-expanded', 'false');
        }
      });
    }

    if (markAllBtn) {
      markAllBtn.addEventListener('click', markAllRead);
    }

    if (pageMarkAllBtn) {
      pageMarkAllBtn.addEventListener('click', async () => {
        await markAllRead();
        window.location.reload();
      });
    }

    document.querySelectorAll('.js-mark-one-read').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const id = btn.getAttribute('data-id');
        if (!id) return;
        await markOneRead(id);
        const item = btn.closest('.notif-item');
        if (item) item.classList.remove('is-unread');
        btn.remove();
      });
    });

    if (document.getElementById('notifBadge')) {
      fetchNotifications();
      setInterval(fetchNotifications, POLL_INTERVAL_MS);
    }
  });
})();
