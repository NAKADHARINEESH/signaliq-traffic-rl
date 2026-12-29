/* ==========================================================================
   SignalIQ Auth Interactions — Password Toggle, Strength Meter & Match Check
   ========================================================================== */

document.addEventListener('DOMContentLoaded', () => {
  // 1. Show / Hide Password Toggle Buttons
  document.querySelectorAll('[data-toggle-password]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const targetId = btn.dataset.togglePassword;
      const input = document.getElementById(targetId);
      if (!input) return;

      const showing = input.type === 'text';
      input.type = showing ? 'password' : 'text';
      btn.setAttribute('aria-label', showing ? 'Show password' : 'Hide password');
      btn.setAttribute('aria-pressed', String(!showing));

      const eyeOpen = btn.querySelector('.icon-eye');
      const eyeClosed = btn.querySelector('.icon-eye-off');
      if (eyeOpen && eyeClosed) {
        eyeOpen.classList.toggle('hidden', !showing);
        eyeClosed.classList.toggle('hidden', showing);
      }
    });
  });

  // 2. Real-Time Password Strength Indicator (Signup & Reset Password)
  const passwordInput = document.querySelector('[data-strength-input]');
  const barsEl = document.getElementById('strength-bars');
  const labelEl = document.getElementById('strength-label');

  if (passwordInput && barsEl && labelEl) {
    const reqs = {
      length: document.getElementById('req-length'),
      upper: document.getElementById('req-upper'),
      lower: document.getElementById('req-lower'),
      number: document.getElementById('req-number'),
    };

    const labels = [
      { text: 'Enter password', cls: 'text-muted' },
      { text: 'Weak', cls: 'text-red' },
      { text: 'Fair', cls: 'text-amber' },
      { text: 'Good', cls: 'text-cyan' },
      { text: 'Strong', cls: 'text-green' },
    ];

    const evaluate = () => {
      const pw = passwordInput.value;
      const checks = {
        length: pw.length >= 8,
        upper: /[A-Z]/.test(pw),
        lower: /[a-z]/.test(pw),
        number: /\d/.test(pw),
      };
      const hasSymbol = /[^A-Za-z0-9]/.test(pw);

      Object.entries(checks).forEach(([key, passed]) => {
        if (reqs[key]) {
          reqs[key].classList.toggle('met', passed);
          const prefix = passed ? '✓ ' : '○ ';
          reqs[key].textContent = prefix + reqs[key].dataset.label;
        }
      });

      let score = Object.values(checks).filter(Boolean).length;
      if (pw.length === 0) {
        score = 0;
      } else if (score === 4 && (pw.length >= 12 || hasSymbol)) {
        score = 4;
      } else if (score === 4) {
        score = 3;
      }

      barsEl.dataset.level = String(score);
      const meta = labels[score];
      labelEl.textContent = meta.text;
      labelEl.className = `fw-600 ${meta.cls}`;
    };

    passwordInput.addEventListener('input', evaluate);
    evaluate();
  }

  // 3. Live Confirm Password Match Feedback
  const confirmInput = document.getElementById('confirm_password');
  const matchHint = document.getElementById('confirm-match-hint');
  if (passwordInput && confirmInput && matchHint) {
    const checkMatch = () => {
      if (!confirmInput.value) {
        matchHint.textContent = '';
        return;
      }
      if (confirmInput.value === passwordInput.value) {
        matchHint.textContent = '✓ Passwords match';
        matchHint.className = 'form-hint text-green';
      } else {
        matchHint.textContent = 'Passwords do not match yet';
        matchHint.className = 'form-hint text-red';
      }
    };
    confirmInput.addEventListener('input', checkMatch);
    passwordInput.addEventListener('input', checkMatch);
  }
});
