(() => {
  const getCsrfToken = () =>
    (window.SmartGate && window.SmartGate.getCsrfToken && window.SmartGate.getCsrfToken()) || '';

  const createKV = (label, value, isMono = false) => {
    const box = document.createElement('div');
    const lbl = document.createElement('div');
    lbl.className = 'detail-kv__label';
    lbl.style.fontSize = '0.72rem';
    lbl.style.textTransform = 'uppercase';
    lbl.style.letterSpacing = '0.06em';
    lbl.style.color = 'var(--text-muted)';
    lbl.textContent = label;

    const val = document.createElement('div');
    val.style.fontWeight = '600';
    if (isMono) val.className = 'mono';
    val.textContent = value || '-';

    box.appendChild(lbl);
    box.appendChild(val);
    return box;
  };

  document.addEventListener('DOMContentLoaded', () => {
    const drawerBackdrop = document.getElementById('passDrawerBackdrop');
    const drawerBody = document.getElementById('drawerBody');
    const drawerPassCode = document.getElementById('drawerPassCode');
    const closeDrawerBtn = document.getElementById('closeDrawerBtn');

    const closeDrawer = () => {
      if (!drawerBackdrop) return;
      drawerBackdrop.classList.remove('is-open');
      drawerBackdrop.setAttribute('aria-hidden', 'true');
    };

    if (closeDrawerBtn) closeDrawerBtn.addEventListener('click', closeDrawer);
    if (drawerBackdrop) {
      drawerBackdrop.addEventListener('click', (e) => {
        if (e.target === drawerBackdrop) closeDrawer();
      });
    }

    document.querySelectorAll('.js-open-drawer').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const passId = btn.getAttribute('data-pass-id');
        if (!passId || !drawerBackdrop || !drawerBody) return;

        drawerPassCode.textContent = 'LOADING...';
        drawerBody.innerHTML = '';
        const loadingText = document.createElement('p');
        loadingText.style.color = 'var(--text-muted)';
        loadingText.textContent = 'Fetching pass details...';
        drawerBody.appendChild(loadingText);
        drawerBackdrop.classList.add('is-open');
        drawerBackdrop.setAttribute('aria-hidden', 'false');

        try {
          const res = await fetch(`/admin/passes/${passId}?format=json`, {
            headers: { Accept: 'application/json' },
            credentials: 'same-origin',
          });
          if (!res.ok) throw new Error('Failed to load');
          const { pass } = await res.json();

          drawerPassCode.textContent = pass.pass_code;
          drawerBody.innerHTML = '';

          const grid = document.createElement('div');
          grid.style.display = 'grid';
          grid.style.gridTemplateColumns = '1fr 1fr';
          grid.style.gap = '14px';
          grid.style.marginBottom = '18px';
          grid.appendChild(createKV('Student', pass.applicant_name));
          grid.appendChild(createKV('Register No', pass.register_number, true));
          grid.appendChild(createKV('Department', pass.department));
          grid.appendChild(createKV('Leaving Date', pass.leaving_date));
          grid.appendChild(
            createKV(
              'Out / Return',
              `${pass.leaving_time || '--:--'} → ${pass.expected_return_time || '--:--'}`,
              true
            )
          );
          grid.appendChild(createKV('Status', pass.status));
          grid.appendChild(createKV('Return Status', pass.return_status));
          drawerBody.appendChild(grid);

          const reasonWrap = document.createElement('div');
          reasonWrap.style.marginBottom = '18px';
          reasonWrap.appendChild(createKV('Reason for Leaving', pass.reason));
          drawerBody.appendChild(reasonWrap);

          if (pass.admin_remark) {
            const remarkWrap = document.createElement('div');
            remarkWrap.style.marginBottom = '18px';
            remarkWrap.appendChild(createKV('Admin Remark', pass.admin_remark));
            drawerBody.appendChild(remarkWrap);
          }

          if (pass.qr_image_url) {
            const qrWrap = document.createElement('div');
            qrWrap.style.textAlign = 'center';
            qrWrap.style.marginBottom = '18px';
            const img = document.createElement('img');
            img.src = pass.qr_image_url;
            img.alt = `QR for ${pass.pass_code}`;
            img.style.width = '180px';
            img.style.height = '180px';
            img.style.borderRadius = '12px';
            img.style.background = '#fff';
            img.style.padding = '8px';
            qrWrap.appendChild(img);
            drawerBody.appendChild(qrWrap);
          }

          if (pass.status === 'Pending') {
            const form = document.createElement('form');
            form.className = 'form-stack';
            form.style.paddingTop = '16px';
            form.style.borderTop = '1px solid var(--border-hairline)';

            const label = document.createElement('label');
            label.className = 'field-label';
            label.textContent = 'Decision Remark (optional)';

            const textarea = document.createElement('textarea');
            textarea.className = 'field-control';
            textarea.maxLength = 300;
            textarea.placeholder = 'Optional remark for student...';

            const actions = document.createElement('div');
            actions.style.display = 'flex';
            actions.style.gap = '10px';

            const approveBtn = document.createElement('button');
            approveBtn.type = 'button';
            approveBtn.className = 'btn btn--success';
            approveBtn.textContent = 'Approve & Mint QR';
            approveBtn.addEventListener('click', async () => {
              approveBtn.disabled = true;
              const r = await fetch(`/admin/passes/${pass.id}/approve`, {
                method: 'POST',
                headers: {
                  'Content-Type': 'application/json',
                  'X-CSRFToken': getCsrfToken(),
                  Accept: 'application/json',
                },
                body: JSON.stringify({ remark: textarea.value }),
                credentials: 'same-origin',
              });
              if (r.ok) window.location.reload();
            });

            const rejectBtn = document.createElement('button');
            rejectBtn.type = 'button';
            rejectBtn.className = 'btn btn--danger';
            rejectBtn.textContent = 'Reject Request';
            rejectBtn.addEventListener('click', async () => {
              if (!window.confirm(`Reject ${pass.pass_code}?`)) return;
              rejectBtn.disabled = true;
              const r = await fetch(`/admin/passes/${pass.id}/reject`, {
                method: 'POST',
                headers: {
                  'Content-Type': 'application/json',
                  'X-CSRFToken': getCsrfToken(),
                  Accept: 'application/json',
                },
                body: JSON.stringify({ remark: textarea.value }),
                credentials: 'same-origin',
              });
              if (r.ok) window.location.reload();
            });

            actions.appendChild(approveBtn);
            actions.appendChild(rejectBtn);
            form.appendChild(label);
            form.appendChild(textarea);
            form.appendChild(actions);
            drawerBody.appendChild(form);
          } else {
            const actionWrap = document.createElement('div');
            actionWrap.style.display = 'flex';
            actionWrap.style.gap = '10px';
            actionWrap.style.flexWrap = 'wrap';

            const link = document.createElement('a');
            link.href = `/admin/passes/${pass.id}`;
            link.className = 'btn btn--ghost';
            link.textContent = 'Open Full Detail Page';
            actionWrap.appendChild(link);

            if (pass.status === 'Approved' && pass.is_used && !pass.is_returned) {
              const retBtn = document.createElement('button');
              retBtn.type = 'button';
              retBtn.className = 'btn btn--primary';
              retBtn.textContent = 'Mark Returned';
              retBtn.addEventListener('click', async () => {
                retBtn.disabled = true;
                const r = await fetch(`/admin/passes/${pass.id}/mark-returned`, {
                  method: 'POST',
                  headers: {
                    'X-CSRFToken': getCsrfToken(),
                    Accept: 'application/json',
                  },
                  credentials: 'same-origin',
                });
                if (r.ok) window.location.reload();
              });
              actionWrap.appendChild(retBtn);
            }

            drawerBody.appendChild(actionWrap);
          }
        } catch (err) {
          drawerBody.textContent = 'Could not load pass details.';
        }
      });
    });

    const rejectBackdrop = document.getElementById('rejectModalBackdrop');
    const rejectSummary = document.getElementById('rejectModalSummary');
    const rejectForm = document.getElementById('rejectModalForm');
    const cancelRejectBtn = document.getElementById('cancelRejectModalBtn');

    document.querySelectorAll('.js-open-reject-modal').forEach((btn) => {
      btn.addEventListener('click', () => {
        const id = btn.getAttribute('data-pass-id');
        const code = btn.getAttribute('data-pass-code');
        const name = btn.getAttribute('data-student-name');
        if (!rejectBackdrop || !rejectForm) return;
        rejectForm.action = `/admin/passes/${id}/reject`;
        rejectSummary.textContent = `Reject gate pass ${code} for ${name}? No QR code will be issued.`;
        rejectBackdrop.classList.add('is-open');
        rejectBackdrop.setAttribute('aria-hidden', 'false');
      });
    });

    if (cancelRejectBtn && rejectBackdrop) {
      const closeRejectModal = () => {
        rejectBackdrop.classList.remove('is-open');
        rejectBackdrop.setAttribute('aria-hidden', 'true');
      };
      cancelRejectBtn.addEventListener('click', closeRejectModal);
      rejectBackdrop.addEventListener('click', (e) => {
        if (e.target === rejectBackdrop) closeRejectModal();
      });
      document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
          closeDrawer();
          closeRejectModal();
        }
      });
    } else {
      document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') closeDrawer();
      });
    }
  });
})();
