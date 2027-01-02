// A source that gives its files itself, and only so many a day, as Z-Library does: made up, its answers from fake.py.
const ask = async (config, host, path) => (await host.fetch(`${config.baseUrl}/${path}`)).json();

export default {
  apiVersion: 1,
  version: '1.0.0',
  type: 'made-up',
  label: 'Made-up library',
  requiresCredential: false,
  credentialKind: null,
  mediaKinds: ['ebook'],
  usesCategories: false,
  seedsBack: false,
  search: (query, config, host) => ask(config, host, `search/all?q=${encodeURIComponent(host.buildSearchText(query))}`),
  test: async () => ({ success: true }),
  async resolveFile(release, config, host) {
    const { url, error } = await ask(config, host, `link/${release.guid}`);
    if (error) throw host.fail('error', error);
    return { url, fileName: `${release.title}.${release.format}`, sizeBytes: null, format: release.format };
  },
  async fetchCover(release, config, host) {
    const r = await host.fetch(release.coverUrl);
    return { bytes: new Uint8Array(await r.arrayBuffer()), contentType: 'image/png' };
  },
};
