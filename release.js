(() => {
  const box = document.querySelector('[data-release-repo]');
  if (!box || !window.fetch) return;
  const repo = box.dataset.releaseRepo;
  if (!/^[A-Za-z0-9_-]+$/.test(repo)) return;
  const link = box.querySelector('a');
  const label = box.dataset.releaseLabel;
  fetch('https://api.github.com/repos/arator68/' + repo + '/releases/latest', {credentials:'omit',headers:{Accept:'application/vnd.github+json'}})
    .then(r => {if (!r.ok) throw new Error('Release unavailable'); return r.json();})
    .then(data => {
      if (typeof data.tag_name !== 'string' || !data.tag_name || data.tag_name.length > 100 || data.draft || data.prerelease) return;
      link.textContent = label + ' ' + data.tag_name;
      const date = new Date(data.published_at);
      if (!Number.isNaN(date.getTime())) {
        const time = document.createElement('time');
        time.dateTime = date.toISOString();
        time.textContent = new Intl.DateTimeFormat(document.documentElement.lang,{dateStyle:'medium',timeZone:'UTC'}).format(date);
        box.append(' · ',time);
      }
    }).catch(() => { /* Keep the direct latest-release link usable without API access. */ });
})();