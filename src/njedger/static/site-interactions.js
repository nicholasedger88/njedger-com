(() => {
  const header = document.querySelector('.site-header');
  if (header) {
    let progressFrame = 0;

    const updateProgress = () => {
      progressFrame = 0;
      const maxScroll = document.documentElement.scrollHeight - window.innerHeight;
      const progress = maxScroll > 0 ? Math.min(1, Math.max(0, window.scrollY / maxScroll)) : 0;
      header.style.setProperty('--reading-progress', progress.toFixed(4));
    };

    const queueProgress = () => {
      if (!progressFrame) progressFrame = window.requestAnimationFrame(updateProgress);
    };

    window.addEventListener('scroll', queueProgress, { passive: true });
    window.addEventListener('resize', queueProgress);
    queueProgress();
  }

  const notebook = document.querySelector('.home-doodle-button');
  if (!notebook) return;

  const area = notebook.closest('.home-doodle-area');
  const speech = area.querySelector('.doodle-speech');
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  let fadeTimer = 0;
  let clearTimer = 0;

  notebook.addEventListener('pointermove', (event) => {
    if (reducedMotion.matches) return;
    const rect = notebook.getBoundingClientRect();
    const x = (event.clientX - rect.left) / rect.width - 0.5;
    const y = (event.clientY - rect.top) / rect.height - 0.5;
    notebook.style.setProperty('--look-x', `${(x * 6).toFixed(1)}px`);
    notebook.style.setProperty('--look-y', `${(y * 4).toFixed(1)}px`);
  });

  notebook.addEventListener('pointerleave', () => {
    notebook.style.removeProperty('--look-x');
    notebook.style.removeProperty('--look-y');
  });

  notebook.addEventListener('click', () => {
    window.clearTimeout(fadeTimer);
    window.clearTimeout(clearTimer);
    speech.textContent = 'hello!';
    area.classList.add('is-speaking');
    fadeTimer = window.setTimeout(() => {
      area.classList.remove('is-speaking');
      clearTimer = window.setTimeout(() => {
        speech.textContent = '';
      }, 600);
    }, 2600);
  });
})();
