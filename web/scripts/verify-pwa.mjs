import assert from 'node:assert/strict';
import { readFile, stat } from 'node:fs/promises';

const dist = new URL('../dist/', import.meta.url);
const index = JSON.parse(
  await readFile(new URL('../../data/question_bank_index.json', import.meta.url), 'utf8')
);
const worker = await readFile(new URL('sw.js', dist), 'utf8');
const html = await readFile(new URL('index.html', dist), 'utf8');
const entry = html.match(/src="[^"]*?(assets\/[^"]+\.js)"/)?.[1];
assert.ok(entry, 'Missing entry script');
const files = [
  entry,
  ...Object.values(index.files)
    .flat()
    .map((name) => 'question-bank/' + name)
];

for (const file of files) {
  const { size } = await stat(new URL(file, dist));
  assert.ok(worker.includes(JSON.stringify(file)), file + ' is missing from the PWA precache');
  console.log(file + ' (' + size.toLocaleString('en-US') + ' bytes)');
}
