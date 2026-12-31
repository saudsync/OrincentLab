// Trains the model from index.html on the collected knowledge.
const fs = require('fs');
const core = fs.readFileSync('index.html', 'utf8').split('<script id="core">')[1].split('</script>')[0];
eval(core + `
const items = JSON.parse(fs.readFileSync('knowledge/data.json', 'utf8'));
const text = items.map(i => i.title + '. ' + i.summary + '\\n').join('').slice(0, 200000);
if (text.length < 200) { console.log('Not enough text yet'); process.exit(0); }
const file = 'knowledge/brain.json';
const saved = fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, 'utf8')) : null;
const merges = saved ? saved.merges : learnBPE(text);
const P = saved ? unpack(saved.weights) : init(256 + merges.length);
const seq = encode(text, merges), step = trainer(P), total = +process.env.STEPS || 3000;
let avg = null;
for (let i = 1; i <= total; i++) {
  const loss = step(seq, (saved ? .0015 : .003) * Math.min(1, i / 100));
  avg = avg === null ? loss : avg * .98 + loss * .02;
  if (i % 500 === 0) console.log(i, avg.toFixed(2));
}
fs.writeFileSync(file, JSON.stringify({ merges, weights: pack(P), steps: (saved ? saved.steps : 0) + total, fromRepo: true }));
`);
