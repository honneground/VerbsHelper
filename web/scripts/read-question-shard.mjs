import { readFile } from 'node:fs/promises';

export async function readQuestionShard(name) {
  const file = new URL('../public/question-bank/' + name, import.meta.url);
  return JSON.parse(await readFile(file, 'utf8'));
}
