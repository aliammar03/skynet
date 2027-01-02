// A private tracker, as MyAnonamouse is: it gives torrents, some to its VIP members alone, and none while too many still wait to be
// seeded. Made up, its answers from fake.py.
const ask = (config, host, path) => host.fetch(`${config.baseUrl}/${path}`);

export default {
  apiVersion: 1,
  version: '1.0.0',
  type: 'made-up-tracker',
  label: 'Made-up tracker',
  requiresCredential: false,
  credentialKind: null,
  mediaKinds: ['ebook', 'audiobook'],
  usesCategories: false,
  seedsBack: true,
  search: async (query, config, host) => (await ask(config, host, `search/all?q=${encodeURIComponent(host.buildSearchText(query))}`)).json(),
  test: async () => ({ success: true }),
  async fetchTorrentFile(release, config, host) {
    const r = await ask(config, host, `torrent/${release.guid}`);
    if (!r.ok) throw host.fail('error', await r.text());
    return new Uint8Array(await r.arrayBuffer());
  },
};
