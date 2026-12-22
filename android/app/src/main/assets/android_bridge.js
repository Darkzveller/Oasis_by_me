/* Dans l'application, il n'y a pas de serveur Flask : les appels à /api/...
   sont transmis au code Python embarqué. Le reste de la page est inchangé. */
(() => {
  const webFetch = window.fetch.bind(window);
  const pending = new Map();
  let nextId = 1;

  window.__oasisReply = (id, text) => {
    const resolve = pending.get(id);
    pending.delete(id);
    if (resolve) resolve(new Response(text, {
      status: JSON.parse(text).ok ? 200 : 502,
      headers: { 'Content-Type': 'application/json' },
    }));
  };

  const call = send => new Promise(resolve => {
    const id = nextId++;
    pending.set(id, resolve);
    send(id);
  });
  const DOCUMENT = '/api/documents/';

  window.fetch = (url, options) => {
    if (url === '/api/login') return call(id => OasisAndroid.login(id, options.body));
    if (url === '/api/logout') return call(id => OasisAndroid.logout(id));
    // Android enregistre et ouvre le fichier lui-même : la page ne reçoit qu'un
    // accusé de réception, et son propre lien de téléchargement reste sans effet
    if (String(url).startsWith(DOCUMENT)) {
      return call(id => OasisAndroid.download(id, decodeURIComponent(url.slice(DOCUMENT.length))));
    }
    return webFetch(url, options);
  };
})();
