import colors from '/home/darthdemono/Code/vellum/sites/palette.mjs'
// Bangladesh laws vault: 1600+ acts, English and Bengali, with legal-style lists.
export default {
  name: 'bdlaw-harvest',
  title: 'BD Law Library (draft)',
  description: 'Draft of the harvested Bangladesh gazettes, codes, circulars and court records, linked to the acts. Local review copy, not published.',
  baseUrl: 'localhost:8090',
  content: '/mnt/wd-blue/BDLAW-harvest/_site-src', out: '/mnt/wd-blue/BDLAW-harvest/_site-dist', cache: '/mnt/wd-blue/BDLAW-harvest/_site-cache',
  ignore: ['private', 'templates', 'node_modules', 'Glossary.md', 'Law Dictionary.md', 'Latin Terms.md', 'Defined Terms', 'Wilson Glossary.md'],
  customCss: '/home/darthdemono/Code/penalcode-harvest/site/harvest.css',
  baseSize: '1.05rem',
  author: 'Jubair Hasan',
  authorUrl: 'https://darthdemono.com',
  authorSameAs: ['https://github.com/darthdemono'],
  jurisdiction: 'Bangladesh',
  volumeTitle: 'Laws of Bangladesh',
  keywords: ['Bangladesh law', 'acts', 'ordinances', 'statutes', 'bdlaws'],
  icon: { text: '§', bg: '#3C5A73', fg: '#F7F4EC', fontFamily: 'Noto Serif', dark: { bg: '#3C5A73', fg: '#F7F4EC' } }, // white section sign on blue in light and dark browser chrome alike
  search: { depth: 'meta' },
  home: '/home/darthdemono/Code/penalcode-harvest/site/harvest-home.md',
  indexSlug: 'bd-act-index',
  indexTitle: 'BD Act Index',
  indexAliases: ['act-index'], // the old address keeps working
  footnoteLabel: 'Footnotes',
  normalizeHeadings: true,
  meta: { show: true, title: 'Act information' },
  tocDepth: 5,
  footer: { links: { 'About this site': '/', 'My Website': 'https://darthdemono.com', 'GitHub': 'https://github.com/darthdemono', 'My Email': 'mailto:darthdemono@gmail.com' } },
  lists: { numericNoDot: true },
  theme: { fonts: { header: ['Noto Serif', 'Noto Serif Bengali'], body: ['Noto Sans', 'Noto Sans Bengali', 'Noto Naskh Arabic', 'Noto Sans Devanagari', 'Noto Sans Telugu', 'Noto Sans Kannada', 'Noto Sans Tamil', 'Noto Sans Gujarati', 'Noto Sans Oriya', 'Noto Sans Malayalam'], code: 'Departure Mono' }, colors },
}
