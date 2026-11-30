(() => {
  const form = document.getElementById('entry-form');
  const type = form?.elements.namedItem('writing_type');
  if (!type) return;

  const title = form.elements.namedItem('title');
  const publication = form.elements.namedItem('published_at');
  const excerptField = document.getElementById('entry-excerpt-field');
  const excerpt = form.elements.namedItem('excerpt');
  const timeZone = form.dataset.siteTimezone;

  function todayDefaults() {
    const now = new Date();
    const title = new Intl.DateTimeFormat('en-GB', {
      timeZone, day: 'numeric', month: 'long', year: 'numeric',
    }).format(now);
    const parts = Object.fromEntries(new Intl.DateTimeFormat('en-GB', {
      timeZone, year: 'numeric', month: '2-digit', day: '2-digit',
      hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
    }).formatToParts(now).map(({ type, value }) => [type, value]));
    const publishedAt = `${parts.year}-${parts.month}-${parts.day}T${parts.hour}:${parts.minute}`;
    return { title, publishedAt };
  }

  function updateType() {
    const diary = type.value === 'diary';
    excerptField.hidden = diary;
    excerpt.disabled = diary;
    if (diary) {
      const defaults = todayDefaults();
      if (!title.value.trim()) title.value = defaults.title;
      if (!publication.value) publication.value = defaults.publishedAt;
    }
  }

  type.addEventListener('change', updateType);
  updateType();
})();
