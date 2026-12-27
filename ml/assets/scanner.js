// Decorative scanner. Geometry comes from the team's Blender bust and MediaPipe mesh.
// Camera frames are handled separately by face-lab.js.
(async function scanner() {
  const host = document.getElementById("hologram");
  const canvas = document.getElementById("bust");
  const space = document.getElementById("space");
  const ctx = space.getContext("2d");
  const reduce = matchMedia("(prefers-reduced-motion: reduce)");
  const response = await fetch("/assets/scanner.bin");
  if (!response.ok) return;
  const binary = await response.arrayBuffer();
  const [vertices, triangles, points, edges] = new Uint32Array(binary, 0, 4);
  let offset = 16;
  function read(Type, count) {
    const result = new Type(binary, offset, count);
    offset += result.byteLength;
    return result;
  }
  const positions = read(Float32Array, vertices * 3);
  const normals = read(Float32Array, vertices * 3);
  const indices = read(Uint16Array, triangles);
  const mask = read(Float32Array, points * 3);
  const lines = read(Uint16Array, edges);
  const stars = Array.from({ length: 230 }, () => [Math.random(), Math.random(), Math.random()]);
  const gl = canvas.getContext("webgl2", { alpha: true, antialias: true });
  let yaw = 0,
    target = 0;
  let width,
    height,
    scale,
    density,
    frame,
    last = -100;
  const scene = gl && setup();
  function setup() {
    const program = gl.createProgram();
    function shader(type, source) {
      const part = gl.createShader(type);
      gl.shaderSource(part, source);
      gl.compileShader(part);
      if (!gl.getShaderParameter(part, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(part));
      gl.attachShader(program, part);
    }
    shader(
      gl.VERTEX_SHADER,
      `#version 300 es
      layout(location=0) in vec3 position;
      layout(location=1) in vec3 normal;
      uniform vec2 scale;
      uniform float angle, layer, size;
      out vec3 n, p;
      void main(){
        float c=cos(angle), s=sin(angle);
        mat3 R=mat3(c,0,-s, 0,1,0, s,0,c);
        p=R*(position+vec3(0,0,layer>0.0 ? .38 : 0.0));
        n=R*normal;
        gl_Position=vec4((p.xy+vec2(0,1.4))*scale,-p.z*.03,1);
        gl_PointSize=size;
      }`,
    );
    shader(
      gl.FRAGMENT_SHADER,
      `#version 300 es
      precision highp float;
      in vec3 n,p;
      out vec4 color;
      uniform float layer, scan;
      void main(){
        vec3 blue=vec3(.03,.82,1.), pink=vec3(1.,.1,.84);
        vec3 tint=mix(blue,pink,smoothstep(-5.,8.,p.x));
        float light=exp(-abs(p.y-scan)*1.6);
        if(layer>0.){
          float brightness=layer==1. ? .62 : .95;
          color=vec4((tint+vec3(.12,.22,.3))*brightness+light*.6,1.);
        }else{
          vec3 N=normalize(n);
          float rim=pow(1.-abs(N.z),2.2);
          float a=max(0.,dot(N,normalize(vec3(-1.,.48,.22))));
          float b=max(0.,dot(N,normalize(vec3(1.,.6,.1))));
          vec3 base=vec3(.046,.036,.16)+vec3(.08,.05,.21)*max(0.,N.y);
          base+=blue*pow(a,3.)*.86+pink*pow(b,3.)*.9+tint*rim*.88;
          base+=vec3(.36,.54,.95)*pow(max(0.,dot(N,normalize(vec3(-.25,.83,.53)))),14.);
          base+=light*blue*.34;
          color=vec4(base,1.);
        }
      }`,
    );
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
    gl.useProgram(program);
    function geometry(coords, normal, index) {
      const vao = gl.createVertexArray();
      gl.bindVertexArray(vao);
      [coords, normal].forEach((data, location) => {
        if (!data) return;
        gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
        gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
        gl.enableVertexAttribArray(location);
        gl.vertexAttribPointer(location, 3, gl.FLOAT, false, 0, 0);
      });
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer());
      gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, index, gl.STATIC_DRAW);
      return vao;
    }
    const body = geometry(positions, normals, indices);
    const wire = geometry(mask, null, lines);
    const uniforms = {};
    for (const name of ["angle", "layer", "scale", "scan", "size"])
      uniforms[name] = gl.getUniformLocation(program, name);
    gl.enable(gl.DEPTH_TEST);
    gl.blendFunc(gl.ONE, gl.ONE);
    return (angle, scan) => {
      gl.viewport(0, 0, canvas.width, canvas.height);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.uniform2f(uniforms.scale, (2 * scale) / width, (2 * scale) / height);
      gl.uniform1f(uniforms.angle, angle);
      gl.uniform1f(uniforms.scan, scan);
      gl.uniform1f(uniforms.size, Math.max(1.4, scale * 0.16) * density);
      gl.bindVertexArray(body);
      gl.uniform1f(uniforms.layer, 0);
      gl.drawElements(gl.TRIANGLES, triangles, gl.UNSIGNED_SHORT, 0);
      gl.enable(gl.BLEND);
      gl.depthMask(false);
      gl.bindVertexArray(wire);
      gl.uniform1f(uniforms.layer, 1);
      gl.drawElements(gl.LINES, edges, gl.UNSIGNED_SHORT, 0);
      gl.uniform1f(uniforms.layer, 2);
      gl.drawArrays(gl.POINTS, 0, points);
      gl.depthMask(true);
      gl.disable(gl.BLEND);
    };
  }

  function drawMask(context, k, angle, mini) {
    const xy = [];
    for (let i = 0; i < mask.length; i += 3) {
      xy.push([(mask[i] * Math.cos(angle) + mask[i + 2] * Math.sin(angle)) * k, -mask[i + 1] * k]);
    }
    context.beginPath();
    for (let i = 0; i < lines.length; i += 2) {
      context.moveTo(...xy[lines[i]]);
      context.lineTo(...xy[lines[i + 1]]);
    }
    context.strokeStyle = mini ? "#a7a1ff" : "#5fedff";
    context.lineWidth = mini ? 0.38 : 0.85;
    context.stroke();
  }
  function drawPoses() {
    document.querySelectorAll("[data-pose]").forEach((el) => {
      const icon = el.getContext("2d");
      icon.setTransform(1, 0, 0, 1, 70, 67);
      icon.clearRect(-70, -67, 140, 140);
      const angle = Number(el.dataset.pose);
      icon.translate(-angle * 12, 0);
      drawMask(icon, 6.3, angle, true);
    });
  }
  new MutationObserver(drawPoses).observe(document.getElementById("tray"), { childList: true });
  drawPoses();

  function background(t) {
    ctx.setTransform(density, 0, 0, density, 0, 0);
    ctx.clearRect(0, 0, width, height);
    for (const [x, y, r] of stars) {
      ctx.fillStyle = r > 0.6 ? "#ab89ff" : "#54e7ff";
      ctx.globalAlpha = 0.47 + 0.36 * Math.sin(t * 1.6 + x * 100);
      ctx.fillRect(x * width, y * height + 4 * Math.sin(t * 0.5 + x * 50), 0.5 + r * 1.55, 0.5 + r * 1.55);
    }
    ctx.translate(width / 2, height / 2);
    const gradient = ctx.createLinearGradient(-width * 0.5, 0, width * 0.5, 0);
    gradient.addColorStop(0, "#00eaff");
    gradient.addColorStop(0.47, "#6464ff");
    gradient.addColorStop(1, "#fa45ff");
    ctx.strokeStyle = gradient;
    ctx.lineWidth = 0.85;
    for (let i = 0; i < 40; i++) {
      ctx.globalAlpha = 0.08 + 0.22 * Math.pow(i / 40, 3);
      ctx.beginPath();
      for (let j = -60; j <= 60; j++) {
        const x = j / 60;
        const y = Math.sin(4 * x + t * 0.42 + i * 0.037) * 0.087 + Math.sin(6 * x - t * 0.32) * 0.039;
        ctx.lineTo(x * width * 0.51, height * (y + 0.05 + i * 0.0026));
      }
      ctx.stroke();
    }
    for (let i = 0; i < 3; i++) {
      ctx.globalAlpha = 0.38 - i * 0.085;
      ctx.beginPath();
      ctx.ellipse(
        0,
        -scale * 1.2,
        scale * (13.7 + i * 2.6),
        scale * (14.1 - i * 1.75),
        0.43 + i * 0.17,
        0,
        Math.PI * 2,
      );
      ctx.stroke();
    }
    ctx.globalAlpha = 1;
  }
  function render(now) {
    if (!reduce.matches) frame = requestAnimationFrame(render);
    if (now - last < 32 || !width) return;
    last = now;
    const t = reduce.matches ? 0 : now / 1000;
    yaw += (target - yaw) * 0.1;
    const angle = reduce.matches ? -0.18 : -0.12 + Math.sin(t * 0.55) * 0.24 + yaw;
    background(t);
    const scan = Math.sin(t * 1.28) * 9;
    host.style.setProperty("--scan", height / 2 - (scan + 1.4) * scale + "px");
    if (scene) scene(angle, scan);
    else drawMask(ctx, scale, angle, false);
  }
  function refresh() {
    cancelAnimationFrame(frame);
    if (host.hidden || document.hidden) return;
    width = host.clientWidth;
    height = host.clientHeight;
    if (!width || !height) return;
    density = Math.min(devicePixelRatio, 2);
    scale = Math.min(width / 36, height / 35);
    for (const el of [space, canvas]) {
      el.width = Math.round(width * density);
      el.height = Math.round(height * density);
    }
    last = -100;
    render(performance.now());
  }
  host.parentElement.addEventListener("pointermove", (e) => {
    target = ((e.clientX - host.getBoundingClientRect().left - width / 2) / width) * 0.62;
  });
  host.parentElement.addEventListener("pointerleave", () => (target = 0));
  new ResizeObserver(refresh).observe(host);
  new MutationObserver(refresh).observe(host, { attributes: true, attributeFilter: ["hidden"] });
  document.addEventListener("visibilitychange", refresh);
  reduce.addEventListener("change", refresh);
  refresh();
})();
