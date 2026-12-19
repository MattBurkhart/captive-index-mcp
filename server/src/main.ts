// Start the server over stdio. The data is checked first; if any file differs, the server does not start.
import { serveStdio } from '@modelcontextprotocol/server/stdio';
import { DataError, loadIndex } from './data.ts';
import type { Index } from './data.ts';
import { createServer } from './server.ts';

let index: Index;
try {
  index = loadIndex();
} catch (e) {
  const why = e instanceof DataError ? e.message : `the data could not be read (${(e as Error).message})`;
  process.stderr.write(`captive-index-mcp refused to start: ${why}\n`);
  process.exit(1);
}

serveStdio(() => createServer(index), {
  onerror: (error) => process.stderr.write(`captive-index-mcp: ${error.message}\n`),
});
