(() => {
  const getCsrfToken = () =>
    (window.SmartGate && window.SmartGate.getCsrfToken && window.SmartGate.getCsrfToken()) || '';

  const renderResult = (data) => {
    const box = document.getElementById('scanResultBox');
    if (!box) return;
    box.style.display = 'block';
    box.innerHTML = '';

    const card = document.createElement('div');
    card.style.padding = '16px';
    card.style.borderRadius = '12px';
    card.style.border = `1px solid ${data.valid ? 'var(--status-approved)' : 'var(--status-rejected)'}`;
    card.style.background = data.valid ? 'var(--status-approved-bg)' : 'var(--status-rejected-bg)';

    const statusLine = document.createElement('div');
    statusLine.className = 'mono';
    statusLine.style.fontWeight = '700';
    statusLine.style.color = data.valid ? 'var(--status-approved)' : 'var(--status-rejected)';
    statusLine.textContent = `${data.status} — ${data.message}`;
    card.appendChild(statusLine);

    if (data.pass) {
      const meta = document.createElement('div');
      meta.style.marginTop = '8px';
      meta.style.fontSize = '0.88rem';
      meta.textContent = `${data.pass.pass_code} · ${data.pass.applicant_name} (${data.pass.register_number}) · ${data.pass.department}`;
      card.appendChild(meta);
    }

    box.appendChild(card);
  };

  const verifyToken = async (token) => {
    if (!token) return;
    const modeInput = document.getElementById('scanModeInput');
    const mode = modeInput ? modeInput.value : 'exit';
    try {
      const res = await fetch('/api/gate/verify', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': getCsrfToken(),
          Accept: 'application/json',
        },
        body: JSON.stringify({ token, mode }),
        credentials: 'same-origin',
      });
      const data = await res.json();
      renderResult(data);
    } catch (err) {
      renderResult({ valid: false, status: 'ERROR', message: 'Network error verifying pass.' });
    }
  };

  document.addEventListener('DOMContentLoaded', () => {
    const modeInput = document.getElementById('scanModeInput');
    document.querySelectorAll('.js-scan-mode').forEach((btn) => {
      btn.addEventListener('click', () => {
        const mode = btn.getAttribute('data-mode') || 'exit';
        if (modeInput) modeInput.value = mode;
        document.querySelectorAll('.js-scan-mode').forEach((b) => {
          const active = b === btn;
          b.classList.toggle('btn--primary', active);
          b.classList.toggle('btn--ghost', !active);
        });
      });
    });

    const form = document.getElementById('manualVerifyForm');
    const input = document.getElementById('manualTokenInput');
    if (form && input) {
      form.addEventListener('submit', (e) => {
        e.preventDefault();
        verifyToken(input.value.trim());
      });
    }

    const startBtn = document.getElementById('startScannerBtn');
    const stopBtn = document.getElementById('stopScannerBtn');
    const fileInput = document.getElementById('qrImageInput');
    const secHint = document.getElementById('cameraSecurityHint');
    let scanner = null;
    let lastScanned = '';

    if (secHint && !window.isSecureContext) {
      secHint.style.display = 'block';
    }

    if (fileInput && typeof window.Html5Qrcode !== 'undefined') {
      fileInput.addEventListener('change', async (e) => {
        const file = e.target.files && e.target.files[0];
        if (!file) return;
        try {
          const fileScanner = new window.Html5Qrcode('qrReader');
          const decodedText = await fileScanner.scanFile(file, true);
          if (input) input.value = decodedText;
          await verifyToken(decodedText);
        } catch (err) {
          renderResult({
            valid: false,
            status: 'QR_NOT_FOUND',
            message: 'Could not detect a SmartGate QR code in that photo. Try a clearer close-up.',
          });
        } finally {
          fileInput.value = '';
        }
      });
    }

    if (startBtn && stopBtn && typeof window.Html5Qrcode !== 'undefined') {
      startBtn.addEventListener('click', async () => {
        try {
          scanner = new window.Html5Qrcode('qrReader');
          startBtn.disabled = true;
          stopBtn.disabled = false;
          await scanner.start(
            { facingMode: 'environment' },
            { fps: 10, qrbox: { width: 250, height: 250 } },
            (decodedText) => {
              if (decodedText !== lastScanned) {
                lastScanned = decodedText;
                if (input) input.value = decodedText;
                verifyToken(decodedText);
              }
            }
          );
        } catch (err) {
          startBtn.disabled = false;
          stopBtn.disabled = true;
          renderResult({
            valid: false,
            status: 'CAMERA_UNAVAILABLE',
            message: 'Live camera requires HTTPS on remote devices. Use "Scan Photo / File" or paste the token manually.',
          });
        }
      });

      stopBtn.addEventListener('click', async () => {
        if (scanner) {
          await scanner.stop();
          await scanner.clear();
          scanner = null;
        }
        startBtn.disabled = false;
        stopBtn.disabled = true;
      });
    }
  });
})();
