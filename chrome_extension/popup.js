alert('popup loaded');

// Load saved settings and stats
chrome.storage.local.get(['settings', 'dailyReps', 'allTimeReps', 'lastDate'], (data) => {
  const today = new Date().toDateString();
  
  if (data.settings) {
    document.getElementById('timer-input').value = data.settings.timerMinutes;
    document.getElementById('pushups-input').value = data.settings.pushupsRequired;
  }

  const dailyReps = data.lastDate === today ? (data.dailyReps || 0) : 0;
  document.getElementById('daily-reps').textContent = dailyReps;
  document.getElementById('alltime-reps').textContent = data.allTimeReps || 0;
});

// Save settings
document.getElementById('save-btn').addEventListener('click', () => {
  const settings = {
    timerMinutes: parseInt(document.getElementById('timer-input').value),
    pushupsRequired: parseInt(document.getElementById('pushups-input').value)
  };

  chrome.runtime.sendMessage({ action: 'updateSettings', settings }, () => {
    const btn = document.getElementById('save-btn');
    btn.textContent = '✅ Saved!';
    setTimeout(() => btn.textContent = 'Save Settings', 1500);
  });
});

// Test block — all tabs
document.getElementById('test-btn').addEventListener('click', () => {
  chrome.tabs.query({}, (tabs) => {
    tabs.forEach(tab => {
      if (tab.url && tab.url.startsWith('http')) {
        chrome.scripting.executeScript({
          target: { tabId: tab.id },
          files: ['content.js']
        }).then(() => {
          setTimeout(() => {
            chrome.tabs.sendMessage(tab.id, { action: 'block' }).catch((e) => {
              console.log('Error blocking tab:', e);
            });
          }, 500);
        }).catch((e) => {
          console.log('Error injecting script:', e);
        });
      }
    });
  });
});