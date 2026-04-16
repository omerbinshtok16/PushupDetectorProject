const DEFAULT_SETTINGS = {
    timerMinutes: 15,
    pushupsRequired: 10
  };
  
  chrome.runtime.onInstalled.addListener(() => {
    chrome.storage.local.set({ 
      settings: DEFAULT_SETTINGS,
      dailyReps: 0,
      allTimeReps: 0,
      lastDate: new Date().toDateString()
    });
    scheduleAlarm();
  });
  
  function scheduleAlarm() {
    chrome.storage.local.get('settings', (data) => {
      const minutes = data.settings?.timerMinutes || 15;
      chrome.alarms.clearAll(() => {
        chrome.alarms.create('pushupAlarm', { periodInMinutes: minutes });
      });
    });
  }
  
  function blockTab(tabId) {
    chrome.scripting.executeScript({
      target: { tabId },
      files: ['content.js']
    }).then(() => {
      setTimeout(() => {
        chrome.tabs.sendMessage(tabId, { action: 'block' }).catch(() => {});
      }, 500);
    }).catch(() => {});
  }
  
  chrome.alarms.onAlarm.addListener((alarm) => {
    if (alarm.name === 'pushupAlarm') {
      chrome.tabs.query({}, (tabs) => {
        tabs.forEach(tab => {
          if (tab.url && tab.url.startsWith('http')) {
            blockTab(tab.id);
          }
        });
      });
    }
  });
  
  chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
    if (msg.action === 'updateSettings') {
      chrome.storage.local.set({ settings: msg.settings });
      scheduleAlarm();
      sendResponse({ status: 'ok' });
    }
  
    if (msg.action === 'addReps') {
      chrome.storage.local.get(['dailyReps', 'allTimeReps', 'lastDate'], (data) => {
        const today = new Date().toDateString();
        let dailyReps = data.lastDate === today ? data.dailyReps : 0;
        dailyReps += msg.reps;
        const allTimeReps = (data.allTimeReps || 0) + msg.reps;
        chrome.storage.local.set({ dailyReps, allTimeReps, lastDate: today });
      });
      sendResponse({ status: 'ok' });
    }
  
    if (msg.action === 'unblock') {
      chrome.tabs.query({}, (tabs) => {
        tabs.forEach(tab => {
          if (tab.url && tab.url.startsWith('http')) {
            chrome.tabs.sendMessage(tab.id, { action: 'unblock' }).catch(() => {});
          }
        });
      });
    }
  
    return true;
  });