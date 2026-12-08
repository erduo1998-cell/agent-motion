import assert from 'node:assert/strict';
import { runPython } from '../scripts/runtime.mjs';
import { mediaEnvironment } from '../scripts/media-tools.mjs';
import test from 'node:test';
import { fileURLToPath } from 'node:url';

test('H3 paid submissions, offline recovery and concurrent slots', () => {
  const script = fileURLToPath(new URL('./h3_cli_cases.py', import.meta.url));
  const result = runPython(script, [], {
    stdio: 'pipe',
    encoding: 'utf8',
    env: { ...mediaEnvironment(), PYTHONDONTWRITEBYTECODE: '1' },
    timeout: 45000,
  });
  assert.equal(result.status, 0, String(result.error || result.stderr));
});
