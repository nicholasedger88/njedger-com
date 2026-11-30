(() => {
  const form = document.getElementById('entry-image-upload');
  const body = document.getElementById('entry-body');
  const list = document.getElementById('entry-image-list');
  const status = document.getElementById('entry-image-status');
  if (!form || !body || !list) return;

  function insertMarker(marker) {
    const start = body.selectionStart;
    const end = body.selectionEnd;
    const before = body.value.slice(0, start);
    const after = body.value.slice(end);
    const insertion = `${before && !before.endsWith('\n\n') ? '\n\n' : ''}${marker}${after && !after.startsWith('\n\n') ? '\n\n' : ''}`;
    body.setRangeText(insertion, start, end, 'end');
    body.focus();
    body.dispatchEvent(new Event('input', { bubbles: true }));
  }

  list.addEventListener('click', (event) => {
    const button = event.target.closest('.insert-entry-image');
    if (button) insertMarker(button.dataset.marker);
  });

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    const button = form.querySelector('button[type="submit"]');
    button.disabled = true;
    status.textContent = 'Uploading and compressing image…';
    try {
      const response = await fetch(form.action, {
        method: 'POST',
        body: new FormData(form),
        credentials: 'same-origin',
        headers: { Accept: 'application/json' },
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || 'Upload failed.');
      insertMarker(result.marker);
      if (!list.querySelector(`[data-image-id="${result.id}"]`)) {
        const card = document.createElement('div');
        card.className = 'admin-entry-image';
        card.dataset.imageId = result.id;
        const image = document.createElement('img');
        image.src = result.thumbnail_url;
        image.alt = '';
        const details = document.createElement('div');
        const name = document.createElement('strong');
        name.textContent = result.filename;
        details.append(name);
        const captionLabel = document.createElement('label');
        captionLabel.textContent = 'Caption ';
        const captionInput = document.createElement('input');
        captionInput.setAttribute('form', 'entry-form');
        captionInput.name = `caption_${result.id}`;
        captionInput.value = result.caption;
        captionInput.maxLength = 500;
        captionInput.placeholder = 'Optional line beneath the image';
        captionLabel.append(captionInput);
        details.append(captionLabel);
        const insert = document.createElement('button');
        insert.type = 'button';
        insert.className = 'insert-entry-image';
        insert.dataset.marker = result.marker;
        insert.textContent = 'Insert at cursor';
        details.append(insert);
        card.append(image, details);
        list.append(card);
      } else {
        list.querySelector(`[data-image-id="${result.id}"] input`).value = result.caption;
      }
      form.reset();
      status.textContent = 'Image inserted. Save the entry to publish this change.';
    } catch (error) {
      status.textContent = error.message;
    } finally {
      button.disabled = false;
    }
  });
})();
