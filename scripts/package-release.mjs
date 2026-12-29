import { fileURLToPath } from 'node:url';
import { runPython } from './runtime.mjs';
const bundles = runPython(fileURLToPath(new URL('./bundles.py', import.meta.url)), ['--check']);
if (bundles.status !== 0) process.exit(bundles.status ?? 1);
const script = fileURLToPath(new URL('./release.py', import.meta.url));
const result = runPython(script, process.argv.slice(2));
if (result.error) console.error(result.error.message);
process.exitCode = result.status ?? 1;
