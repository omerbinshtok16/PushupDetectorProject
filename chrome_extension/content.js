if (typeof window.pushupInjected === 'undefined') {
  window.pushupInjected = true;

  let blocked = false;
  let overlay = null;
  let pollInterval = null;
  let previewInterval = null;
  let previewUrl = null;
  let hasSeenFrame = false;
  let sessionStartedAt = 0;

  function createOverlay(required) {
    overlay = document.createElement('div');
    overlay.id = 'pushup-overlay';
    overlay.style.cssText = `
      position: fixed;
      top: 0; left: 0;
      width: 100%; height: 100%;
      background: rgba(0, 0, 0, 0.95);
      z-index: 999999;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      color: white;
      font-family: Arial, sans-serif;
    `;

    overlay.innerHTML = `
      <h1 style="font-size: 48px; margin-bottom: 10px;">Time to Move!</h1>
      <p style="font-size: 24px; margin-bottom: 20px;">Do <b>${required} pushups</b> to unlock</p>
      <img id="camera-feed" src=""
           style="width: 400px; height: 300px; border-radius: 12px; border: 3px solid #00ff88; margin-bottom: 20px;" />
      <div id="pushup-count" style="font-size: 80px; font-weight: bold; color: #00ff88;">0</div>
      <p style="font-size: 20px; margin-top: 10px;">pushups done</p>
      <p id="pushup-status" style="font-size: 18px; color: #aaa; margin-top: 20px;">Starting camera...</p>
    `;

    document.body.appendChild(overlay);
    const cameraFeed = document.getElementById('camera-feed');
    if (cameraFeed) {
      cameraFeed.addEventListener('error', () => {
        const statusEl = document.getElementById('pushup-status');
        if (statusEl) {
          statusEl.textContent = 'Camera stream failed to load. Keep server.py running and use Test Block on an http(s) website tab.';
        }
      });
    }
  }

  function removeOverlay() {
    if (overlay) {
      overlay.remove();
      overlay = null;
    }
    if (pollInterval) {
      clearInterval(pollInterval);
      pollInterval = null;
    }
    if (previewInterval) {
      clearInterval(previewInterval);
      previewInterval = null;
    }
    if (previewUrl) {
      URL.revokeObjectURL(previewUrl);
      previewUrl = null;
    }
    hasSeenFrame = false;
    sessionStartedAt = 0;
  }

  function startPreviewLoop() {
    previewInterval = setInterval(async () => {
      try {
        const feedEl = document.getElementById('camera-feed');
        if (!feedEl) return;
        const frameRes = await fetch('http://127.0.0.1:5000/frame');
        if (!frameRes.ok) return;
        const blob = await frameRes.blob();
        if (previewUrl) {
          URL.revokeObjectURL(previewUrl);
        }
        previewUrl = URL.createObjectURL(blob);
        feedEl.src = previewUrl;
      } catch (e) {
        // Ignore transient frame fetch errors while server warms up.
      }
    }, 200);
  }

  async function startSession(required) {
    try {
      const startRes = await fetch('http://127.0.0.1:5000/start', {
        method: 'POST'
      });
      if (!startRes.ok) {
        throw new Error(`Start failed: ${startRes.status}`);
      }
      sessionStartedAt = Date.now();
      document.getElementById('pushup-status').textContent = 'Starting camera and model...';
      startPreviewLoop();

      pollInterval = setInterval(async () => {
        try {
          const res = await fetch('http://127.0.0.1:5000/count');
          const data = await res.json();
          document.getElementById('pushup-count').textContent = data.count;

          if (data.error) {
            document.getElementById('pushup-status').textContent = `Detection error: ${data.error}`;
            return;
          }
          if (!data.has_frame) {
            const seconds = Math.floor((Date.now() - sessionStartedAt) / 1000);
            document.getElementById('pushup-status').textContent = `Warming up camera/model... ${seconds}s`;
          } else if (!hasSeenFrame) {
            hasSeenFrame = true;
            document.getElementById('pushup-status').textContent = 'Camera active — do your pushups!';
          }

          if (data.count >= required) {
            clearInterval(pollInterval);
            document.getElementById('pushup-status').textContent = 'Unlocking...';
            chrome.runtime.sendMessage({ action: 'addReps', reps: data.count });
            await fetch('http://127.0.0.1:5000/stop', { method: 'POST' });
            setTimeout(removeOverlay, 1000);
            blocked = false;
          }
        } catch (e) {
          document.getElementById('pushup-status').textContent = 'Server not running! Run server.py first.';
        }
      }, 500);
    } catch (e) {
      document.getElementById('pushup-status').textContent = 'Server not running! Run server.py first.';
    }
  }

  chrome.runtime.onMessage.addListener((msg) => {
    if (msg.action === 'block' && !blocked) {
      blocked = true;
      chrome.storage.local.get('settings', (data) => {
        const required = data.settings?.pushupsRequired || 10;
        createOverlay(required);
        startSession(required);
      });
    }

    if (msg.action === 'unblock') {
      blocked = false;
      removeOverlay();
    }
  });
}