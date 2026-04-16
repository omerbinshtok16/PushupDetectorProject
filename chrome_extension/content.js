if (typeof window.pushupInjected === 'undefined') {
    window.pushupInjected = true;
  
    let blocked = false;
    let overlay = null;
    let pollInterval = null;
  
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
        <h1 style="font-size: 48px; margin-bottom: 10px;">🏋️ Time to Move!</h1>
        <p style="font-size: 24px; margin-bottom: 20px;">Do <b>${required} pushups</b> to unlock</p>
        <img id="camera-feed" src="http://127.0.0.1:5000/video" 
             style="width: 400px; height: 300px; border-radius: 12px; border: 3px solid #00ff88; margin-bottom: 20px;" />
        <div id="pushup-count" style="font-size: 80px; font-weight: bold; color: #00ff88;">0</div>
        <p style="font-size: 20px; margin-top: 10px;">pushups done</p>
        <p id="pushup-status" style="font-size: 18px; color: #aaa; margin-top: 20px;">Starting camera...</p>
      `;
  
      document.body.appendChild(overlay);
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
    }
  
    async function startSession(required) {
      try {
        await fetch('http://127.0.0.1:5000/start', { method: 'POST' });
        document.getElementById('pushup-status').textContent = 'Camera active — do your pushups!';
  
        pollInterval = setInterval(async () => {
          try {
            const res = await fetch('http://127.0.0.1:5000/count');
            const data = await res.json();
            document.getElementById('pushup-count').textContent = data.count;
  
            if (data.count >= required) {
              clearInterval(pollInterval);
              document.getElementById('pushup-status').textContent = '✅ Unlocking...';
              chrome.runtime.sendMessage({ action: 'addReps', reps: data.count });
              await fetch('http://127.0.0.1:5000/stop', { method: 'POST' });
              setTimeout(removeOverlay, 1000);
              blocked = false;
            }
          } catch (e) {
            document.getElementById('pushup-status').textContent = '⚠️ Server not running!';
          }
        }, 500);
      } catch (e) {
        document.getElementById('pushup-status').textContent = '⚠️ Server not running! Run server.py first.';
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