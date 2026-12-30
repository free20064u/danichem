(() => {
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  document.querySelectorAll('[data-count-up]').forEach((element) => {
    const rawValue = element.dataset.countUp;
    const target = Number(rawValue);
    if (!Number.isFinite(target)) return;

    const prefix = element.dataset.countPrefix || '';
    const suffix = element.dataset.countSuffix || '';
    const decimalIndex = rawValue.indexOf('.');
    const decimals = decimalIndex === -1 ? 0 : Math.min(rawValue.length - decimalIndex - 1, 2);
    const format = (value) => new Intl.NumberFormat('en', {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    }).format(value);

    if (reduceMotion) {
      element.textContent = `${prefix}${format(target)}${suffix}`;
      return;
    }

    const startTime = performance.now();
    const duration = 320;
    const update = (now) => {
      const progress = Math.min((now - startTime) / duration, 1);
      const eased = 1 - (1 - progress) ** 3;
      element.textContent = `${prefix}${format(target * eased)}${suffix}`;
      if (progress < 1) window.requestAnimationFrame(update);
    };
    window.requestAnimationFrame(update);
  });

  if (!reduceMotion) {
    document.querySelectorAll('.dc-chart-bar').forEach((bar) => {
      window.requestAnimationFrame(() => bar.classList.add('is-animated'));
    });

    document.querySelectorAll('[data-chart-line]').forEach((line) => {
      const length = line.getTotalLength();
      line.style.strokeDasharray = `${length}`;
      line.style.strokeDashoffset = `${length}`;
      window.requestAnimationFrame(() => {
        line.style.strokeDashoffset = '0';
      });
    });
  }

  document.querySelectorAll('.staff-content table tbody').forEach((tbody) => {
    const observer = new MutationObserver((records) => {
      records.forEach((record) => {
        record.addedNodes.forEach((node) => {
          if (node instanceof HTMLTableRowElement) {
            node.classList.add('dc-row-new');
            window.setTimeout(() => node.classList.remove('dc-row-new'), 350);
          }
        });
      });
    });
    observer.observe(tbody, { childList: true });
  });

  document.querySelectorAll('.dc-toast').forEach((element) => {
    new bootstrap.Toast(element, {
      autohide: element.dataset.bsAutohide !== 'false',
      delay: Number(element.dataset.bsDelay) || 4000,
    }).show();
  });
})();
