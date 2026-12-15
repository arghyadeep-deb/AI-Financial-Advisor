import { build, createServer } from 'vite';
import config from '../vite.config.js';

// Load the ESM config directly. Vite 5 bundles config files with esbuild,
// whose parent-directory scans fail in restricted Windows worktrees.
const options = { ...config, configFile: false };
if (process.argv.includes('--dev')) {
  const server = await createServer(options);
  await server.listen();
  server.printUrls();
} else {
  await build(options);
}
