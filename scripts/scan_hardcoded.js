const fs = require('fs');
const path = require('path');

function scanDir(dir) {
  const files = fs.readdirSync(dir);
  for (const f of files) {
    const full = path.join(dir, f);
    if (fs.statSync(full).isDirectory()) {
      if (f !== 'node_modules' && f !== '.next') scanDir(full);
    } else if (full.endsWith('.ts') || full.endsWith('.tsx')) {
      const content = fs.readFileSync(full, 'utf8');
      const lines = content.split('\n');
      lines.forEach((line, idx) => {
        const trimmed = line.trim();
        // Check for literal numbers, percentages, or hardcoded labels
        if (
          /\b(95%?|42|365|100|200)\b/.test(trimmed) ||
          trimmed.includes('confidence') ||
          trimmed.includes('horizon') ||
          trimmed.includes('compound_poisson') ||
          trimmed.includes('simulated') ||
          trimmed.includes('predicted') ||
          trimmed.includes('observed') ||
          trimmed.includes('user_provided')
        ) {
          console.log(`${path.relative('frontend', full)}:${idx + 1}: ${trimmed}`);
        }
      });
    }
  }
}

scanDir('frontend/src');

