(function () {
  'use strict';

  var GUILD_ID = '1495287698217504868';
  var WIDGET_URL = 'https://discord.com/api/guilds/' + GUILD_ID + '/widget.json';
  var TIMEOUT_MS = 5000;
  var REFRESH_MS = 60000;
  var MAX_AVATARS = 5;
  var AVATAR_HOSTS = {
    'cdn.discordapp.com': true,
    'media.discordapp.net': true,
    'cdn.discord.com': true
  };

  var root = document.getElementById('home-discord-widget');
  if (!root) return;

  var liveEl = root.querySelector('.home-discord-live');
  var countEl = root.querySelector('.home-discord-count');
  var nameEl = root.querySelector('.home-discord-name');
  var avatarsEl = root.querySelector('.home-discord-avatars');
  if (!liveEl || !countEl || !nameEl || !avatarsEl) return;

  var hasLiveData = false;
  var inFlight = false;
  var lastFetchAt = 0;
  var refreshTimer = null;

  function isSafeAvatarUrl(url) {
    if (typeof url !== 'string' || !url) return false;
    try {
      var parsed = new URL(url);
      return parsed.protocol === 'https:' && AVATAR_HOSTS[parsed.hostname] === true;
    } catch (err) {
      return false;
    }
  }

  function parseWidget(data) {
    if (!data || typeof data !== 'object') return null;
    var count = data.presence_count;
    if (typeof count !== 'number' || !isFinite(count) || count < 0) return null;
    count = Math.floor(count);

    var name = typeof data.name === 'string' ? data.name.trim() : '';
    var avatars = [];
    var members = Array.isArray(data.members) ? data.members : [];
    for (var i = 0; i < members.length && avatars.length < MAX_AVATARS; i++) {
      var member = members[i];
      var avatarUrl = member && member.avatar_url;
      if (isSafeAvatarUrl(avatarUrl)) avatars.push(avatarUrl);
    }

    return { count: count, name: name, avatars: avatars };
  }

  function renderAvatars(urls) {
    avatarsEl.textContent = '';
    if (!urls.length) {
      avatarsEl.hidden = true;
      return;
    }

    avatarsEl.hidden = false;
    for (var i = 0; i < urls.length; i++) {
      var img = document.createElement('img');
      img.src = urls[i];
      img.alt = '';
      img.width = 32;
      img.height = 32;
      img.decoding = 'async';
      img.referrerPolicy = 'no-referrer';
      avatarsEl.appendChild(img);
    }
  }

  function showLive(parsed) {
    countEl.textContent = parsed.count + ' ONLINE NOW';
    if (parsed.name) {
      nameEl.textContent = parsed.name;
      nameEl.hidden = false;
    } else {
      nameEl.textContent = '';
      nameEl.hidden = true;
    }
    renderAvatars(parsed.avatars);
    liveEl.hidden = false;
    root.classList.add('is-live');
    hasLiveData = true;
  }

  function showFallback() {
    if (hasLiveData) return;
    liveEl.hidden = true;
    root.classList.remove('is-live');
    countEl.textContent = '';
    nameEl.textContent = '';
    avatarsEl.textContent = '';
  }

  function fetchWidget() {
    if (inFlight) return;
    if (typeof fetch !== 'function') {
      showFallback();
      return;
    }

    inFlight = true;
    var controller = typeof AbortController === 'function' ? new AbortController() : null;
    var timeoutId = setTimeout(function () {
      if (controller) controller.abort();
    }, TIMEOUT_MS);

    var options = { cache: 'no-store', credentials: 'omit' };
    if (controller) options.signal = controller.signal;

    fetch(WIDGET_URL, options)
      .then(function (response) {
        if (!response || !response.ok) return null;
        return response.json();
      })
      .then(function (data) {
        var parsed = parseWidget(data);
        if (parsed) {
          showLive(parsed);
          lastFetchAt = Date.now();
        } else {
          showFallback();
        }
      })
      .catch(function () {
        showFallback();
      })
      .then(function () {
        clearTimeout(timeoutId);
        inFlight = false;
      });
  }

  function scheduleRefresh() {
    if (refreshTimer) clearInterval(refreshTimer);
    refreshTimer = setInterval(function () {
      if (document.visibilityState === 'hidden') return;
      fetchWidget();
    }, REFRESH_MS);
  }

  document.addEventListener('visibilitychange', function () {
    if (document.visibilityState !== 'visible') return;
    if (Date.now() - lastFetchAt >= REFRESH_MS) fetchWidget();
  });

  fetchWidget();
  scheduleRefresh();
})();
