(() => {
  const showFieldError = (group, msg) => {
    group.classList.remove('is-valid');
    group.classList.add('has-error');
    let errEl = group.querySelector('.field-error.js-client-err');
    if (!errEl) {
      errEl = document.createElement('span');
      errEl.className = 'field-error js-client-err';
      group.appendChild(errEl);
    }
    errEl.textContent = msg;
  };

  const clearFieldError = (group, isValid) => {
    group.classList.remove('has-error');
    const errEl = group.querySelector('.field-error.js-client-err');
    if (errEl) errEl.remove();
    if (isValid) {
      group.classList.add('is-valid');
    } else {
      group.classList.remove('is-valid');
    }
  };

  const validateControl = (control) => {
    const group = control.closest('.field-group');
    if (!group) return true;

    const value = control.value.trim();
    if (control.hasAttribute('required') && !value) {
      showFieldError(group, 'This field is required.');
      return false;
    }

    const minLen = control.getAttribute('minlength');
    if (minLen && value.length < parseInt(minLen, 10)) {
      showFieldError(group, `Must be at least ${minLen} characters.`);
      return false;
    }

    const maxLen = control.getAttribute('maxlength');
    if (maxLen && value.length > parseInt(maxLen, 10)) {
      showFieldError(group, `Must not exceed ${maxLen} characters.`);
      return false;
    }

    if (control.type === 'email' && value && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)) {
      showFieldError(group, 'Please enter a valid email address.');
      return false;
    }

    if (control.type === 'date' && value) {
      const minDate = control.getAttribute('min');
      const maxDate = control.getAttribute('max');
      if (minDate && value < minDate) {
        showFieldError(group, 'Date cannot be in the past.');
        return false;
      }
      if (maxDate && value > maxDate) {
        showFieldError(group, `Date must be on or before ${maxDate}.`);
        return false;
      }
    }

    clearFieldError(group, Boolean(value));
    return true;
  };

  document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('[data-no-autofill]').forEach((input) => {
      const unlock = () => {
        if (input.hasAttribute('readonly')) {
          input.removeAttribute('readonly');
        }
      };
      input.addEventListener('pointerdown', unlock, { passive: true });
      input.addEventListener('touchstart', unlock, { passive: true });
      input.addEventListener('focus', unlock);
      input.addEventListener('keydown', unlock);
    });

    document.querySelectorAll('[data-toggle-password]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const wrap = btn.closest('.password-input-wrap');
        const input = wrap ? wrap.querySelector('input') : null;
        if (!input) return;
        const showing = input.type === 'text';
        input.type = showing ? 'password' : 'text';
        btn.setAttribute('aria-label', showing ? 'Show password' : 'Hide password');
        btn.setAttribute('aria-pressed', String(!showing));
        const eyeOn = btn.querySelector('.js-eye-open');
        const eyeOff = btn.querySelector('.js-eye-closed');
        if (eyeOn && eyeOff) {
          eyeOn.style.display = showing ? 'inline-block' : 'none';
          eyeOff.style.display = showing ? 'none' : 'inline-block';
        }
      });
    });

    document.querySelectorAll('[data-char-counter]').forEach((textarea) => {
      const counterId = textarea.getAttribute('data-char-counter');
      const counterEl = document.getElementById(counterId);
      const max = textarea.getAttribute('maxlength') || '500';
      const updateCount = () => {
        if (counterEl) {
          counterEl.textContent = `${textarea.value.length} / ${max}`;
        }
      };
      updateCount();
      textarea.addEventListener('input', updateCount);
    });

    document.querySelectorAll('form[data-validate-form]').forEach((form) => {
      const controls = form.querySelectorAll('.field-control');
      controls.forEach((ctrl) => {
        ctrl.addEventListener('blur', () => validateControl(ctrl));
        ctrl.addEventListener('input', () => {
          if (ctrl.closest('.field-group')?.classList.contains('has-error')) {
            validateControl(ctrl);
          }
        });
      });

      form.addEventListener('submit', (e) => {
        let allValid = true;
        controls.forEach((ctrl) => {
          if (!validateControl(ctrl)) allValid = false;
        });

        const pw = form.querySelector('input[name="password"]');
        const cpw = form.querySelector('input[name="confirm_password"]');
        if (pw && cpw && cpw.value !== pw.value) {
          showFieldError(cpw.closest('.field-group'), 'Passwords do not match.');
          allValid = false;
        }

        const outTime = form.querySelector('input[name="leaving_time"]');
        const retTime = form.querySelector('input[name="expected_return_time"]');
        if (outTime && retTime && outTime.value && retTime.value && retTime.value <= outTime.value) {
          showFieldError(
            retTime.closest('.field-group'),
            'Expected return time must be later than out-time.'
          );
          allValid = false;
        }

        if (!allValid) {
          e.preventDefault();
          return;
        }

        const submitBtn = form.querySelector('[data-submit-btn]');
        if (submitBtn) {
          submitBtn.classList.add('is-loading');
          submitBtn.disabled = true;
        }
      });
    });
  });
})();
