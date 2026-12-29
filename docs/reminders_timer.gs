// Runs in Google Apps Script (script.google.com) and tells the site to send the reminders.
// The secret is not written here: Project Settings > Script Properties > REMINDER_KEY
const SITE = 'https://medreminder-ljem.onrender.com/reminders/send/';

function sendReminders() {
  const hour = Number(Utilities.formatDate(new Date(), 'Asia/Bahrain', 'H'));
  if (hour < 6) return; // the free server sleeps from midnight to 6
  const key = PropertiesService.getScriptProperties().getProperty('REMINDER_KEY');
  const answer = UrlFetchApp.fetch(SITE, {
    method: 'post',
    headers: { 'X-Reminder-Key': key },
    muteHttpExceptions: true,
  });
  console.log(answer.getResponseCode(), answer.getContentText().slice(0, 100));
}

// Run this one time only
function start() {
  ScriptApp.getProjectTriggers().forEach((trigger) => ScriptApp.deleteTrigger(trigger));
  ScriptApp.newTrigger('sendReminders').timeBased().everyMinutes(10).create();
  sendReminders();
}
