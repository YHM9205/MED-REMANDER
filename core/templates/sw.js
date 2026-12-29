self.addEventListener('push', function (event) {
  var data = {};
  try { data = event.data.json(); } catch (e) {}
  event.waitUntil(self.registration.showNotification(data.title || 'MED-Reminder', {
    body: data.body || '',
    icon: '{% load static %}{% static "core/app-icon-192.png" %}',
    badge: '{% static "core/app-icon-192.png" %}',
    data: { url: data.url || '/' }
  }));
});

self.addEventListener('notificationclick', function (event) {
  event.notification.close();
  var url = new URL(event.notification.data.url, self.location.origin).href;
  event.waitUntil(clients.matchAll({ type: 'window', includeUncontrolled: true }).then(function (pages) {
    for (var i = 0; i < pages.length; i++) {
      if ('navigate' in pages[i]) {
        return pages[i].focus().then(function (page) { return page.navigate(url); }).catch(function () { return clients.openWindow(url); });
      }
    }
    return clients.openWindow(url);
  }));
});
