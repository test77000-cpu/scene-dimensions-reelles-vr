// glb -> glTF JSON avec tampon embarqué (le serveur d'artefacts refuse .glb/.bin) ; garde le tampon de secours meshopt (sans données)
const fs = require('fs'); const [inp, out] = process.argv.slice(2);
const b = fs.readFileSync(inp); let o = 12, json, bin;
while (o < b.length) { const len = b.readUInt32LE(o), type = b.readUInt32LE(o + 4), d = b.subarray(o + 8, o + 8 + len);
  if (type === 0x4E4F534A) json = JSON.parse(d.toString()); else bin = d; o += 8 + len; }
json.buffers[0] = { byteLength: json.buffers[0].byteLength, uri: 'data:application/octet-stream;base64,' + bin.subarray(0, json.buffers[0].byteLength).toString('base64') };
fs.writeFileSync(out, JSON.stringify(json)); console.log(out, fs.statSync(out).size);
