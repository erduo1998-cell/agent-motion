import { readdirSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import path from 'node:path';
import { root, runPython } from './runtime.mjs';

const testRoot = path.join(root, 'tests');
// Run subprocess-heavy suites directly to keep their pipes out of the Node
// test worker reporting channel on Windows.
const direct = ['render-window.test.mjs'];
const tests = readdirSync(testRoot)
  .filter(name => name.endsWith('.test.mjs') && !direct.includes(name))
  .sort()
  .map(name => path.join(testRoot, name));
const commands = [['--test', ...tests], ...direct.map(name => [path.join(testRoot, name)])];
for (const args of commands) {
  const result = spawnSync(process.execPath, args, { cwd: root, stdio: 'inherit', windowsHide: true });
  if (result.error) console.error(result.error.message);
  if (result.status !== 0) process.exitCode = result.status ?? 1;
}

const matching = runPython(path.join(testRoot, 'template_match_test.py'));
if (matching.error) console.error(matching.error.message);
if (matching.status !== 0) process.exitCode = matching.status ?? 1;

const studio = runPython(path.join(testRoot, 'studio_install.py'));
if (studio.error) console.error(studio.error.message);
if (studio.status !== 0) process.exitCode = studio.status ?? 1;
