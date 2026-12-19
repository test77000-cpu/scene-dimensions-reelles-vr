const { chromium } = require('playwright');
const fs = require('fs');
(async () => {
  const b = await chromium.launch({ args: ['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'] });
  const p = await b.newPage();
  p.on('pageerror', e => console.log('PAGEERR', e.message));
  await p.goto('http://localhost:8765/index.html?nolm'); 
  await p.waitForFunction(() => window.augereau && window.augereau.people && window.augereau.trees && window.augereau.cars, null, { timeout: 60000 });
  const b64 = await p.evaluate(async () => {
    const THREE = await import('three');
    const { GLTFExporter } = await import('three/addons/exporters/GLTFExporter.js');
    const { mergeGeometries } = await import('three/addons/utils/BufferGeometryUtils.js');
    const A = window.augereau, world = A.merged[0].parent; world.updateMatrixWorld(true);
    const inv = new THREE.Matrix4().copy(world.matrixWorld).invert();
    const out = new THREE.Scene();
    const avg = mat => { const c = mat.color ? mat.color.clone() : new THREE.Color(1, 1, 1); const img = mat.map && mat.map.image; if (img && img.width) { const cv = document.createElement('canvas'); cv.width = cv.height = 1; const g = cv.getContext('2d'); g.drawImage(img, 0, 0, 1, 1); const d = g.getImageData(0, 0, 1, 1).data; c.multiply(new THREE.Color().setRGB(d[0] / 255, d[1] / 255, d[2] / 255, THREE.SRGBColorSpace)); } return c; };
    A.merged.forEach((m, i) => {
      const g = new THREE.BufferGeometry(); for (const k of ['position', 'normal']) g.setAttribute(k, m.geometry.attributes[k]); g.setAttribute('uv', m.geometry.attributes.uv1);
      const o = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ color: avg(m.material) })); o.name = (m.userData.ground ? 'LMG_' : 'LMA_') + i; out.add(o);
    });
    // obstacles qui portent ombre (arbres, voitures, foule immobile, gendarmes, voiture cassée, gravats)
    let k = 0; const M = new THREE.Matrix4(), R = new THREE.Matrix4();
    world.traverse(o => {
      if (!o.isMesh || A.merged.includes(o) || o.isSkinnedMesh || !o.visible) return;
      if (o.material.transparent || o.material.isShaderMaterial) return;
      let geo;
      R.multiplyMatrices(inv, o.matrixWorld);
      if (o.isInstancedMesh) {
        const list = [];
        for (let i = 0; i < o.count; i++) { o.getMatrixAt(i, M); if (Math.abs(M.determinant()) < 1e-9) continue; const g = o.geometry.clone(); for (const kk of Object.keys(g.attributes)) if (kk !== 'position' && kk !== 'normal') g.deleteAttribute(kk); g.applyMatrix4(new THREE.Matrix4().multiplyMatrices(R, M)); list.push(g.index ? g.toNonIndexed() : g); }
        if (!list.length) return; geo = mergeGeometries(list);
      } else { geo = o.geometry.clone(); for (const kk of Object.keys(geo.attributes)) if (kk !== 'position' && kk !== 'normal') geo.deleteAttribute(kk); geo.applyMatrix4(R); }
      const c = o.material.color ? o.material.color.clone() : new THREE.Color(.5, .5, .5);
      const mm = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: c })); mm.name = 'CAST_' + (k++); out.add(mm);
    });
    const glb = await new GLTFExporter().parseAsync(out, { binary: true });
    let s = ''; const u = new Uint8Array(glb); for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode.apply(null, u.subarray(i, i + 32768)); return btoa(s);
  });
  fs.writeFileSync('bakescene.glb', Buffer.from(b64, 'base64'));
  console.log('ok', fs.statSync('bakescene.glb').size);
  await b.close();
})();
