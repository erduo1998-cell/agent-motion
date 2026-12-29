import { runPython, root } from './runtime.mjs';
import path from 'node:path';

const args = process.argv.slice(2);
if (args.includes('--workflow')) throw Error('请按安装指南将可选工作流装在独立的项目目录。');
const job = runPython(path.join(root, 'install.py'), ['--from-dir', path.join(root, 'downloads'), ...args]);
if (job.error) console.error(job.error.message);
process.exitCode = job.status ?? 1;
