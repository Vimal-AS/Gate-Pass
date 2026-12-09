(() => {
  const prefersReducedMotion =
    window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  const initSmoothScroll = () => {
    if (prefersReducedMotion || typeof window.Lenis === 'undefined') return;
    const lenis = new window.Lenis({
      duration: 1.05,
      easing: (t) => Math.min(1, 1.001 - Math.pow(2, -10 * t)),
      smoothWheel: true,
    });
    function raf(time) {
      lenis.raf(time);
      requestAnimationFrame(raf);
    }
    requestAnimationFrame(raf);
  };

  const initGsapReveals = () => {
    if (prefersReducedMotion || typeof window.gsap === 'undefined') return;
    const gsap = window.gsap;

    if (typeof window.ScrollTrigger !== 'undefined') {
      gsap.registerPlugin(window.ScrollTrigger);
    }

    const heroLines = document.querySelectorAll('.gs-hero-line');
    if (heroLines.length) {
      gsap.from(heroLines, {
        yPercent: 105,
        opacity: 0,
        duration: 0.65,
        stagger: 0.12,
        ease: 'power3.out',
      });
    }

    const reveals = document.querySelectorAll('.gs-reveal');
    if (reveals.length) {
      gsap.from(reveals, {
        y: 18,
        opacity: 0,
        duration: 0.52,
        stagger: 0.07,
        ease: 'power3.out',
        clearProps: 'transform,opacity',
      });
    }

    const scrollEls = document.querySelectorAll('.gs-scroll-reveal');
    if (scrollEls.length && typeof window.ScrollTrigger !== 'undefined') {
      scrollEls.forEach((el) => {
        gsap.from(el, {
          y: 22,
          opacity: 0,
          duration: 0.55,
          ease: 'power3.out',
          clearProps: 'transform,opacity',
          scrollTrigger: {
            trigger: el,
            start: 'top 88%',
            once: true,
          },
        });
      });
    }
  };

  const initTiltCards = () => {
    if (prefersReducedMotion) return;
    document.querySelectorAll('[data-tilt]').forEach((card) => {
      card.addEventListener('mousemove', (e) => {
        const rect = card.getBoundingClientRect();
        const x = e.clientX - rect.left;
        const y = e.clientY - rect.top;
        const rx = ((y - rect.height / 2) / rect.height) * -5;
        const ry = ((x - rect.width / 2) / rect.width) * 5;
        card.style.transform = `perspective(900px) rotateX(${rx}deg) rotateY(${ry}deg)`;
        card.style.setProperty('--glare-x', `${x}px`);
        card.style.setProperty('--glare-y', `${y}px`);
      });

      card.addEventListener('mouseleave', () => {
        card.style.transform = '';
      });
    });
  };

  const initMagneticButtons = () => {
    if (prefersReducedMotion) return;
    document.querySelectorAll('[data-magnetic]').forEach((btn) => {
      btn.addEventListener('mousemove', (e) => {
        const rect = btn.getBoundingClientRect();
        const dx = (e.clientX - rect.left - rect.width / 2) * 0.16;
        const dy = (e.clientY - rect.top - rect.height / 2) * 0.16;
        btn.style.transform = `translate3d(${dx}px, ${dy}px, 0)`;
      });
      btn.addEventListener('mouseleave', () => {
        btn.style.transform = '';
      });
    });
  };

  const initCountUps = () => {
    const els = document.querySelectorAll('[data-countup]');
    els.forEach((el) => {
      const target = parseInt(el.getAttribute('data-countup') || '0', 10);
      if (Number.isNaN(target) || target === 0 || prefersReducedMotion) {
        el.textContent = String(target);
        return;
      }
      const duration = 550;
      const start = performance.now();
      const step = (now) => {
        const progress = Math.min(1, (now - start) / duration);
        const eased = 1 - Math.pow(1 - progress, 3);
        el.textContent = String(Math.round(target * eased));
        if (progress < 1) requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    });
  };

  const initDesktopCursor = () => {
    if (prefersReducedMotion || window.matchMedia('(pointer: coarse)').matches) return;
    const follower = document.getElementById('cursorFollower');
    if (!follower) return;

    window.addEventListener('mousemove', (e) => {
      follower.style.opacity = '0.7';
      follower.style.transform = `translate3d(${e.clientX - 11}px, ${e.clientY - 11}px, 0)`;
    });
    document.addEventListener('mouseleave', () => {
      follower.style.opacity = '0';
    });
  };

  const initApprovalConfetti = () => {
    if (prefersReducedMotion) return;
    const ticket = document.querySelector('[data-approved-celebrate]');
    const canvas = document.getElementById('confettiCanvas');
    if (!ticket || !canvas) return;

    const passCode = ticket.getAttribute('data-approved-celebrate');
    const seenKey = `smartgate-celebrated-${passCode}`;
    try {
      if (sessionStorage.getItem(seenKey)) return;
      sessionStorage.setItem(seenKey, '1');
    } catch (err) {}

    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    canvas.width = window.innerWidth;
    canvas.height = window.innerHeight;

    const colors = ['#10b981', '#06b6d4', '#6366f1', '#f59e0b'];
    const particles = Array.from({ length: 42 }, () => ({
      x: canvas.width / 2 + (Math.random() - 0.5) * 140,
      y: canvas.height * 0.35,
      vx: (Math.random() - 0.5) * 9,
      vy: -(Math.random() * 6 + 3),
      size: Math.random() * 6 + 4,
      color: colors[Math.floor(Math.random() * colors.length)],
      alpha: 1,
    }));

    const tick = () => {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      let alive = false;
      particles.forEach((p) => {
        p.x += p.vx;
        p.y += p.vy;
        p.vy += 0.22;
        p.alpha -= 0.015;
        if (p.alpha > 0) {
          alive = true;
          ctx.globalAlpha = p.alpha;
          ctx.fillStyle = p.color;
          ctx.fillRect(p.x, p.y, p.size, p.size * 0.65);
        }
      });
      ctx.globalAlpha = 1;
      if (alive) {
        requestAnimationFrame(tick);
      } else {
        ctx.clearRect(0, 0, canvas.width, canvas.height);
      }
    };
    requestAnimationFrame(tick);
  };

  document.addEventListener('DOMContentLoaded', () => {
    initSmoothScroll();
    initGsapReveals();
    initTiltCards();
    initMagneticButtons();
    initCountUps();
    initDesktopCursor();
    initApprovalConfetti();
  });
})();
