/* Builds a Three.js group from the /scene.json description. Plan (x, y) -> world (x, -z), metres. */
(function (root) {
  function makeLabel(THREE, text) {
    var c = document.createElement("canvas");
    c.width = 256; c.height = 64;
    var g = c.getContext("2d");
    g.fillStyle = "rgba(26, 20, 16, 0.86)"; g.fillRect(0, 0, 256, 64);
    g.strokeStyle = "rgba(229, 173, 134, 0.55)"; g.lineWidth = 4; g.strokeRect(2, 2, 252, 60);
    g.fillStyle = "#faf6f1"; g.font = "bold 26px sans-serif"; g.textAlign = "center"; g.textBaseline = "middle";
    g.fillText(text, 128, 34);
    var tex = new THREE.CanvasTexture(c);
    var sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true, depthTest: false }));
    sp.scale.set(2.4, 0.6, 1);
    return sp;
  }

  function buildHouse(THREE, data, opts) {
    opts = opts || {};
    var house = new THREE.Group();
    var groups = { floors: new THREE.Group(), walls: new THREE.Group(), glass: new THREE.Group(),
                   furniture: new THREE.Group(), lights: new THREE.Group(), labels: new THREE.Group() };
    Object.keys(groups).forEach(function (k) { house.add(groups[k]); });

    // ground (plot)
    var ground = new THREE.Mesh(new THREE.PlaneGeometry(data.plot.w, data.plot.d),
                                new THREE.MeshLambertMaterial({ color: 0x2b221c }));
    ground.rotation.x = -Math.PI / 2;
    ground.position.set(data.plot.w / 2, -0.02, -data.plot.d / 2);
    house.add(ground);

    data.floors.forEach(function (f) {
      var shape = new THREE.Shape();
      f.polygon.forEach(function (p, i) { if (i === 0) shape.moveTo(p[0], p[1]); else shape.lineTo(p[0], p[1]); });
      var m = new THREE.Mesh(new THREE.ShapeGeometry(shape), new THREE.MeshLambertMaterial({ color: f.color, side: THREE.DoubleSide }));
      m.rotation.x = -Math.PI / 2; m.position.y = 0.01;
      groups.floors.add(m);
      var lab = makeLabel(THREE, f.name);
      lab.position.set(f.cx, 0.9, -f.cy);
      groups.labels.add(lab);
    });

    var wallMat = new THREE.MeshLambertMaterial({ color: 0xf4eee6 });
    var edgeMat = new THREE.LineBasicMaterial({ color: 0x6f5e50 });
    data.walls.forEach(function (w) {
      var h = w.z1 - w.z0, vertical = Math.abs(w.x0 - w.x1) < 1e-9;
      var len = vertical ? (w.y1 - w.y0) : (w.x1 - w.x0);
      var geo = vertical ? new THREE.BoxGeometry(w.t, h, len) : new THREE.BoxGeometry(len, h, w.t);
      var m = new THREE.Mesh(geo, wallMat);
      m.position.set((w.x0 + w.x1) / 2, (w.z0 + w.z1) / 2, -(w.y0 + w.y1) / 2);
      m.add(new THREE.LineSegments(new THREE.EdgesGeometry(geo), edgeMat));
      groups.walls.add(m);
    });

    var glassMat = new THREE.MeshLambertMaterial({ color: 0x7fb8e6, transparent: true, opacity: 0.35 });
    data.glass.forEach(function (g) {
      var h = g.z1 - g.z0, vertical = Math.abs(g.x0 - g.x1) < 1e-9;
      var len = vertical ? (g.y1 - g.y0) : (g.x1 - g.x0);
      var m = new THREE.Mesh(vertical ? new THREE.BoxGeometry(0.04, h, len) : new THREE.BoxGeometry(len, h, 0.04), glassMat);
      m.position.set((g.x0 + g.x1) / 2, (g.z0 + g.z1) / 2, -(g.y0 + g.y1) / 2);
      groups.glass.add(m);
    });

    data.furniture.forEach(function (f) {
      var m = new THREE.Mesh(new THREE.BoxGeometry(f.x1 - f.x0, f.h, f.y1 - f.y0),
                             new THREE.MeshLambertMaterial({ color: f.color }));
      m.position.set((f.x0 + f.x1) / 2, f.h / 2 + 0.01, -(f.y0 + f.y1) / 2);
      m.add(new THREE.LineSegments(new THREE.EdgesGeometry(m.geometry), new THREE.LineBasicMaterial({ color: 0x333333 })));
      groups.furniture.add(m);
    });

    var lightMat = new THREE.MeshBasicMaterial({ color: 0xffd54f });
    data.lights.forEach(function (l) {
      var m = new THREE.Mesh(new THREE.SphereGeometry(0.1, 10, 8), lightMat);
      m.position.set(l.x, l.z, -l.y);
      groups.lights.add(m);
    });
    groups.lights.visible = false;

    house.userData.groups = groups;
    return house;
  }

  root.SceneBuilder = { buildHouse: buildHouse };
  if (typeof module !== "undefined") module.exports = root.SceneBuilder;
})(typeof window !== "undefined" ? window : globalThis);
