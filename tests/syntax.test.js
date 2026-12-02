// Compiles every inline <script> of index.html and the viewer so a syntax slip fails CI.
const fs = require('fs'), vm = require('vm'), path = require('path');
let bad = 0;
for (const file of ['index.html', 'docs/assets/viewer.html']) {
  const html = fs.readFileSync(path.join(__dirname, '..', file), 'utf8');
  const scripts = [...html.matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/g)];
  scripts.forEach((m, i) => {
    try { new vm.Script(m[1], { filename: `${file}#script${i}` }); console.log(`ok   ${file} script ${i + 1}/${scripts.length}`); }
    catch (e) { bad++; console.log(`FAIL ${file} script ${i + 1}: ${e.message}`); }
  });
  if (!scripts.length) { bad++; console.log(`FAIL ${file}: no inline scripts found`); }
}
process.exit(bad ? 1 : 0);
