(() => {
  'use strict';

  const id = 'G-SH3XEV8SEK';
  const key = 'reelix-analytics-consent-v1';
  let choice = null;
  try {
    const stored = localStorage.getItem(key);
    if (stored === 'granted' || stored === 'denied') choice = stored;
  } catch { /* The editor works even if storage is unavailable. */ }

  const denied = {
    analytics_storage: 'denied',
    ad_storage: 'denied',
    ad_user_data: 'denied',
    ad_personalization: 'denied'
  };
  const permitted = { ...denied, analytics_storage: 'granted' };
  const disableKey = 'ga-disable-' + id;
  let initialized = false;

  function enableAnalytics() {
    window[disableKey] = false;
    if (!initialized) {
      initialized = true;
      window.dataLayer = window.dataLayer || [];
      window.gtag = function () { window.dataLayer.push(arguments); };
      window.gtag('consent', 'default', denied);
      window.gtag('consent', 'update', permitted);
      window.gtag('js', new Date());
      window.gtag('config', id, {
        allow_google_signals: false,
        allow_ad_personalization_signals: false
      });
      const tag = document.createElement('script');
      tag.async = true;
      tag.src = 'https://www.googletagmanager.com/gtag/js?id=' + id;
      document.head.append(tag);
    } else {
      window.gtag('consent', 'update', permitted);
      window.gtag('config', id, {
        allow_google_signals: false,
        allow_ad_personalization_signals: false
      });
    }
  }

  function disableAnalytics() {
    window[disableKey] = true;
    if (initialized) window.gtag('consent', 'update', denied);
    for (const cookie of document.cookie.split(';')) {
      const name = cookie.split('=')[0].trim();
      if (/^_ga(?:_[A-Z0-9]+)?$/.test(name)) {
        document.cookie = name + '=; Max-Age=0; path=/; SameSite=Lax; Secure';
        document.cookie = name + '=; Max-Age=0; path=/; domain=' + location.hostname + '; SameSite=Lax; Secure';
      }
    }
  }

  const panel = document.createElement('section');
  panel.className = 'analytics-choice';
  panel.id = 'analytics-choice';
  panel.hidden = true;
  panel.setAttribute('aria-labelledby', 'analytics-title');
  panel.innerHTML = `
    <h2 id="analytics-title">Optional analytics</h2>
    <p>Allow Google Analytics to measure website visits and usage? You can use Reelix without analytics. <a href="/privacy">Privacy policy</a></p>
    <div class="analytics-actions">
      <button type="button" data-choice="denied">Decline</button>
      <button type="button" data-choice="granted">Allow analytics</button>
    </div>`;
  document.body.append(panel);
  let opener = null;

  function select(next) {
    const previous = choice;
    choice = next;
    try { localStorage.setItem(key, next); } catch {}
    if (next === 'granted' && previous !== 'granted') enableAnalytics();
    if (next === 'denied') disableAnalytics();
    panel.hidden = true;
    if (opener) { opener.focus(); opener = null; }
  }

  panel.querySelectorAll('[data-choice]').forEach(button => {
    button.addEventListener('click', () => select(button.dataset.choice));
  });
  document.querySelectorAll('[data-analytics-settings]').forEach(button => {
    button.hidden = false;
    button.setAttribute('aria-controls', panel.id);
    button.addEventListener('click', () => {
      opener = button;
      panel.hidden = false;
      panel.querySelector('button').focus();
    });
  });

  if (choice === 'granted') enableAnalytics();
  else {
    disableAnalytics();
    if (choice === null) panel.hidden = false;
  }
})();
