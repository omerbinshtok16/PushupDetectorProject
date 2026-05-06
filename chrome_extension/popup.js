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

document.getElementById('save-btn').addEventListener('click', () => {
  const settings = {
    timerMinutes: parseInt(document.getElementById('timer-input').value),
    pushupsRequired: parseInt(document.getElementById('pushups-input').value)
  };

  chrome.runtime.sendMessage({ action: 'updateSettings', settings }, () => {
    const btn = document.getElementById('save-btn');
    btn.textContent = 'Saved!';
    setTimeout(() => btn.textContent = 'Save Settings', 1500);
  });
});

document.getElementById('test-btn').addEventListener('click', () => {
  chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
    if (tabs[0] && tabs[0].url.startsWith('http')) {
      chrome.scripting.executeScript({
        target: { tabId: tabs[0].id },
        files: ['content.js']
      }).then(() => {
        setTimeout(() => {
          chrome.tabs.sendMessage(tabs[0].id, { action: 'block' });
        }, 500);
      });
    } else {
      alert('Please open a real website first!');
    }
  });
});