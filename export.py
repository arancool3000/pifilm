# export.py - turns a Blender animation into one file that pifilm can draw.
#   blender -b film.blend -P export.py -- out.pf [--fps 60] [--frames 1 302] [--size 1920 1080]
# Works in Blender 4.2 to 5.1. The .blend itself is never changed.
import bpy, sys, os, math, struct, time, tempfile, hashlib
import numpy as np
from mathutils import Matrix, Vector
A = sys.argv[sys.argv.index('--') + 1:]; OUT = A[0]
def opt(name, n, default):
    return [float(x) for x in A[A.index(name) + 1:A.index(name) + 1 + n]] if name in A else default
T0 = time.time(); scn = bpy.context.scene; r = scn.render; notes = set()
base_fps = r.fps / r.fps_base; fps = opt('--fps', 1, [base_fps])[0]
f0, f1 = opt('--frames', 2, [scn.frame_start, scn.frame_end])
W, H = [int(x) for x in opt('--size', 2, [r.resolution_x * r.resolution_percentage // 100, r.resolution_y * r.resolution_percentage // 100])]
step = base_fps / fps; NF = int(math.floor((f1 - f0) / step + 1e-6)) + 1
PIECES = [(OUT, 0, NF)]
if '--pieces' in A:      # one of several helpers: helper H of N reads every Nth piece of P frames; OUT is then a folder
    h, n, p = [int(x) for x in A[A.index('--pieces') + 1].split('/')]; cut = [min(NF, 8 * k) for k in range(n)] + list(range(min(NF, 8 * n), NF, p)) + [NF]      # short pieces first, so that drawing can start early
    PIECES = [(os.path.join(OUT, f'{k}.pf'), cut[k], cut[k + 1]) for k in range(h, len(cut) - 1, n) if cut[k + 1] > cut[k]]
blur = r.use_motion_blur; shut = r.motion_blur_shutter * step if blur else 0.0
where = {'START': (0, 1), 'CENTER': (-.5, .5), 'END': (-1, 0)}[getattr(r, 'motion_blur_position', 'CENTER')]
NS = 2 if blur else 1
for o in scn.objects:                      # what the final render shows, not what the editor shows
    try:
        o.hide_viewport = False; o.hide_set(False)
        for m in o.modifiers: m.show_viewport = m.show_render
    except Exception: pass

# ---------------------------------------------------------------- materials
def src(sock): return sock.links[0].from_node if sock.is_linked else None
def val(sock, depth=0):
    """a constant for a socket: follows simple nodes, takes the middle of patterns"""
    n = src(sock)
    if n is None or depth > 8:
        v = getattr(sock, 'default_value', 0); return tuple(v)[:3] if hasattr(v, '__len__') else v
    t = n.bl_idname
    if t in ('ShaderNodeRGB', 'ShaderNodeValue'):
        v = n.outputs[0].default_value; return tuple(v)[:3] if hasattr(v, '__len__') else v
    if t == 'ShaderNodeValToRGB': return tuple(n.color_ramp.evaluate(fl(val(n.inputs[0], depth + 1))))[:3]
    if t == 'ShaderNodeMix' and n.data_type == 'RGBA':
        f, a, b = fl(val(n.inputs[0], depth + 1)), col(val(n.inputs[6], depth + 1)), col(val(n.inputs[7], depth + 1))
        m = {'MULTIPLY': lambda x, y: x * y, 'ADD': lambda x, y: x + y, 'SCREEN': lambda x, y: 1 - (1 - x) * (1 - y)}.get(n.blend_type, lambda x, y: y)
        return tuple(x + (m(x, y) - x) * f for x, y in zip(a, b))
    if t == 'ShaderNodeMath':
        a, b = fl(val(n.inputs[0], depth + 1)), fl(val(n.inputs[1], depth + 1))
        return {'ADD': a + b, 'SUBTRACT': a - b, 'MULTIPLY': a * b, 'DIVIDE': a / b if b else 0}.get(n.operation, a)
    if t in ('ShaderNodeTexNoise', 'ShaderNodeTexVoronoi', 'ShaderNodeTexMusgrave', 'ShaderNodeTexWave'): return .5
    if t == 'ShaderNodeTexImage': return (1, 1, 1)
    if t == 'ShaderNodeHueSaturation': return val(n.inputs['Color'], depth + 1)
    if t in ('ShaderNodeLayerWeight', 'ShaderNodeFresnel'): return .1
    notes.add('simplified a ' + t[10:] + ' node')
    v = getattr(sock, 'default_value', 0); return tuple(v)[:3] if hasattr(v, '__len__') else v
def fl(v): return float(sum(v) / len(v)) if hasattr(v, '__len__') else float(v)
def col(v): return tuple(v) if hasattr(v, '__len__') else (v, v, v)
def image_of(sock, depth=0):
    n = src(sock)
    if n is None or depth > 6: return None
    if n.bl_idname == 'ShaderNodeTexImage': return n.image
    for s in n.inputs:
        if s.type == 'RGBA' and (i := image_of(s, depth + 1)): return i
TEX = []
def tex_index(img):
    if img is None or img.size[0] == 0: return -1
    if img.name not in [i.name for i in TEX]: TEX.append(img)
    return [i.name for i in TEX].index(img.name)
def inp(n, *names):
    for x in names:
        if x in n.inputs: return n.inputs[x]
def shade(n, depth=0):
    """dict(base, alpha, emit, rough, metal, spec, tex, wipe) for a shader node"""
    d = dict(base=(.8, .8, .8), alpha=1., emit=(0, 0, 0), rough=.5, metal=0., spec=.5, tex=-1, wipe=(-1, 0, 0, 0))
    if n is None or depth > 6: return d
    t = n.bl_idname
    if t == 'ShaderNodeBsdfPrincipled':
        b = n.inputs['Base Color']; d['base'] = col(val(b)); d['tex'] = tex_index(image_of(b)); d['rough'] = fl(val(n.inputs['Roughness'])); d['metal'] = fl(val(n.inputs['Metallic']))
        s = inp(n, 'Specular IOR Level', 'Specular'); d['spec'] = fl(val(s)) if s else .5
        e = inp(n, 'Emission Color', 'Emission'); k = fl(val(n.inputs['Emission Strength'])); d['emit'] = tuple(x * k for x in col(val(e)))
        tr = inp(n, 'Transmission Weight', 'Transmission'); a = n.inputs['Alpha']; m = src(a)
        # a wipe: alpha from an object-space axis minus a moving number, through Map Range
        if m is not None and m.bl_idname == 'ShaderNodeMapRange' and (q := src(m.inputs['Value'])) is not None and q.bl_idname == 'ShaderNodeMath' and q.operation == 'SUBTRACT' \
           and (x := src(q.inputs[0])) is not None and x.bl_idname == 'ShaderNodeSeparateXYZ':
            axis = 'XYZ'.index(q.inputs[0].links[0].from_socket.name); d['wipe'] = (axis, fl(val(q.inputs[1])), fl(val(m.inputs['From Min'])), fl(val(m.inputs['From Max'])))
        else: d['alpha'] = fl(val(a))
        if tr and fl(val(tr)) > .5: d['alpha'] = .25
    elif t in ('ShaderNodeBsdfDiffuse', 'ShaderNodeSubsurfaceScattering', 'ShaderNodeBsdfSheen', 'ShaderNodeBsdfVelvet', 'ShaderNodeBsdfTranslucent'):
        b = n.inputs['Color']; d.update(base=col(val(b)), tex=tex_index(image_of(b)), rough=1., spec=0.)
    elif t in ('ShaderNodeBsdfGlossy', 'ShaderNodeBsdfAnisotropic', 'ShaderNodeBsdfMetallic'):
        c = inp(n, 'Color', 'Base Color'); d.update(base=col(val(c)), rough=fl(val(n.inputs['Roughness'])), metal=1.)
    elif t == 'ShaderNodeEmission': k = fl(val(n.inputs['Strength'])); d.update(base=(0, 0, 0), emit=tuple(x * k for x in col(val(n.inputs['Color']))), tex=-1, spec=0.)
    elif t in ('ShaderNodeBsdfGlass', 'ShaderNodeBsdfRefraction'): d.update(base=col(val(n.inputs['Color'])), alpha=.25, rough=max(.05, fl(val(n.inputs['Roughness']))))
    elif t == 'ShaderNodeBsdfTransparent': d.update(alpha=0.)
    elif t in ('ShaderNodeMixShader', 'ShaderNodeAddShader'):
        k = 1 if t == 'ShaderNodeAddShader' else 0; a, b = shade(src(n.inputs[1 - k]), depth + 1), shade(src(n.inputs[2 - k]), depth + 1); f = .5 if k else fl(val(n.inputs[0]))
        lerp = lambda x, y: tuple(p + (q - p) * f for p, q in zip(x, y)) if hasattr(x, '__len__') else x + (y - x) * f
        for q in ('base', 'alpha', 'emit', 'rough', 'metal', 'spec'): d[q] = lerp(a[q], b[q])
        if k: d['emit'] = tuple(x + y for x, y in zip(a['emit'], b['emit']))
        d['tex'] = a['tex'] if a['tex'] >= 0 else b['tex']
    else: notes.add('no match for the ' + t[10:] + ' shader')
    return d
def output(m):
    for n in m.node_tree.nodes:
        if n.bl_idname == 'ShaderNodeOutputMaterial' and n.is_active_output: return n
def haze_of(m):
    if not m or not m.node_tree: return None
    o = output(m); n = src(o.inputs['Volume']) if o else None
    if n is None or src(o.inputs['Surface']) is not None: return None
    c = inp(n, 'Color'); de = inp(n, 'Density'); an = inp(n, 'Anisotropy')
    return (fl(val(de)), *col(val(c)), fl(val(an)) if an else 0.)
MATS = [None]
def mat_id(m):
    if m is None: return 0
    n = m.name_full
    for i, x in enumerate(MATS):
        if x == n: return i
    MATS.append(n); return len(MATS) - 1
def mat_row(name, dg):
    d = shade(None)
    if name:
        m = bpy.data.materials[name].evaluated_get(dg)
        if m.node_tree and (o := output(m)): d = shade(src(o.inputs['Surface']))
        elif not m.node_tree: d.update(base=tuple(m.diffuse_color)[:3], rough=m.roughness, metal=m.metallic)
    return [*d['base'], d['alpha'], *d['emit'], d['rough'], d['metal'], d['spec'], *d['wipe'], d['tex'], 0]

# ---------------------------------------------------------------- shapes
PARTS, SEEN, INST, KEY, LOC = [], {}, [], {}, []      # LOC: how each object stretches its shape
def add_object(ob):
    """splits an evaluated object by material; returns [(part, material)]"""
    me = ob.to_mesh()
    if me is None or len(me.polygons) == 0: ob.to_mesh_clear(); return []
    me.calc_loop_triangles(); nl, nt = len(me.loops), len(me.loop_triangles)
    co = np.empty(len(me.vertices) * 3, 'f4'); me.vertices.foreach_get('co', co); lv = np.empty(nl, 'i4'); me.loops.foreach_get('vertex_index', lv)
    no = np.empty(nl * 3, 'f4'); me.corner_normals.foreach_get('vector', no)
    uv = np.zeros(nl * 2, 'f4')
    if me.uv_layers.active: me.uv_layers.active.data.foreach_get('uv', uv)
    tri = np.empty(nt * 3, 'i4'); me.loop_triangles.foreach_get('loops', tri); mi = np.empty(nt, 'i4'); me.loop_triangles.foreach_get('material_index', mi)
    slots_tex = [1 for q in ob.material_slots if q.material and q.material.node_tree and any(z.bl_idname == 'ShaderNodeTexImage' for z in q.material.node_tree.nodes)]
    P, N, U, tri = co.reshape(-1, 3)[lv], no.reshape(-1, 3), uv.reshape(-1, 2), tri.reshape(-1, 3); res = []
    for k in np.unique(mi):
        t = tri[mi == k]; used, idx = np.unique(t, return_inverse=True); p, n, u = P[used], N[used], U[used]; idx = idx.astype('u4').ravel()
        lo, hi = p.min(0), p.max(0); s = hi - lo; s[s < 1e-5 * max(s.max(), 1e-9)] = max(s.max(), 1e-9); c = (lo + hi) / 2      # a shape is kept in a box of size 1, so that boxes of any size are one shape
        p = ((p - c) / s).astype('f4'); n = n * s; n = (n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)).astype('f4')
        h = hashlib.md5(np.round(p + 0., 3).tobytes() + np.round(n + 0., 2).tobytes() + (np.round(u, 4).tobytes() if len(slots_tex) else b'') + idx.tobytes()).digest()
        if h not in SEEN: SEEN[h] = len(PARTS); PARTS.append((p, n, u, idx))
        slots = ob.material_slots; m = slots[min(k, len(slots) - 1)].material if len(slots) else None; res.append((SEEN[h], mat_id(m), Matrix.Translation([float(x) for x in c]) @ Matrix.Diagonal([*[float(x) for x in s], 1.])))
    ob.to_mesh_clear(); return res
def moving_shape(o):
    d = o.data; return bool(getattr(d, 'shape_keys', None)) or (o.type != 'MESH' and d.animation_data is not None and d.animation_data.action is not None) or any(m.show_render and m.type == 'NODES' or m.type in ('ARMATURE', 'CLOTH', 'SOFT_BODY', 'FLUID', 'OCEAN', 'WAVE', 'MESH_SEQUENCE_CACHE', 'BUILD', 'PARTICLE_INSTANCE') for m in o.modifiers)

# ---------------------------------------------------------------- the world as a small picture
def sky():
    w = scn.world; env = np.zeros((32, 64, 3), 'f4')
    if w is None: return env
    s = bpy.data.scenes.new('pf_sky'); s.world = w; s.render.engine = 'CYCLES'; s.cycles.device = 'CPU'; s.cycles.samples = 1; s.cycles.use_denoising = False
    c = bpy.data.cameras.new('pf_sky'); o = bpy.data.objects.new('pf_sky', c); s.collection.objects.link(o); s.camera = o; c.type = 'PANO'
    try: c.panorama_type = 'EQUIRECTANGULAR'
    except Exception: c.cycles.panorama_type = 'EQUIRECTANGULAR'
    o.rotation_euler = (math.pi / 2, 0, -math.pi / 2); s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = 64, 32, 100; s.render.use_compositing = False
    s.view_settings.view_transform = 'Raw' if 'Raw' in [i.identifier for i in s.view_settings.bl_rna.properties['view_transform'].enum_items] else 'Standard'
    s.render.image_settings.file_format = 'OPEN_EXR'; s.render.image_settings.color_depth = '32'; p = os.path.join(tempfile.mkdtemp(), 'sky.exr'); s.render.filepath = p
    try:
        bpy.ops.render.render(write_still=True, scene='pf_sky'); i = bpy.data.images.load(p); i.colorspace_settings.name = 'Non-Color' if 'Non-Color' in [x.identifier for x in i.colorspace_settings.bl_rna.properties['name'].enum_items] else i.colorspace_settings.name
        a = np.empty(64 * 32 * 4, 'f4'); i.pixels.foreach_get(a); env = a.reshape(32, 64, 4)[:, :, :3].copy(); os.remove(p)
    except Exception as e: notes.add('sky left black: ' + str(e)[:80])
    bpy.data.scenes.remove(s); return env
ENV = sky()
def look():
    """Blender's own colours (AgX, Filmic, looks, exposure...) as a table of 48x48x48 colours, made by Blender itself"""
    if scn.view_settings.view_transform in ('Standard', 'Raw') and scn.view_settings.look in ('None', '') and not scn.view_settings.use_curve_mapping: return None
    n = 48; v = 2 ** (np.arange(n) / (n - 1) * 16.5 - 12.47393); v[0] = 0; a = np.ones((n, n * n, 4), 'f4')
    for b in range(n): a[:, b * n:(b + 1) * n, 0] = v[None, :]; a[:, b * n:(b + 1) * n, 1] = v[:, None]; a[:, b * n:(b + 1) * n, 2] = v[b]
    i = bpy.data.images.new('pf_look', n * n, n, float_buffer=True, alpha=False); i.pixels.foreach_set(a.ravel()); f = r.image_settings; keep = (f.file_format, f.color_depth, f.color_mode); p = os.path.join(tempfile.mkdtemp(), 'look.png')
    f.file_format = 'PNG'; f.color_depth = '16'; f.color_mode = 'RGB'; i.save_render(p, scene=scn); f.file_format = keep[0]
    j = bpy.data.images.load(p); j.colorspace_settings.name = 'Non-Color'; o = np.empty(n * n * n * 4, 'f4'); j.pixels.foreach_get(o); os.remove(p); o = o.reshape(n, n * n, 4)[:, :, :3].reshape(n, n, n, 3).transpose(1, 0, 2, 3)      # blue, green, red
    q = (np.clip(o, 0, 1) * 1023 + .5).astype('u4'); return (q[..., 0] | q[..., 1] << 10 | q[..., 2] << 20 | np.uint32(3 << 30)).astype('<u4')
try: LOOK = look()
except Exception as e: LOOK = None; notes.add('colour look worked out with a formula: ' + str(e)[:90])

# ---------------------------------------------------------------- every frame
def m34(m): return [m[i][j] for i in range(3) for j in range(4)]
def comp():
    g = getattr(scn, 'compositing_node_group', None) or (getattr(scn, 'node_tree', None) if getattr(scn, 'use_nodes', False) else None); c = [0.] * 16; c[0] = c[3] = 1.
    if g is None or not r.use_compositing: return c
    def gi(n, k, d):
        try:
            if k in n.inputs: return n.inputs[k].default_value
        except Exception: pass
        return getattr(n, k.lower().replace(' ', '_'), d)
    for n in g.nodes:
        if n.mute: continue
        if n.bl_idname == 'CompositorNodeGlare':
            t = str(gi(n, 'Type', getattr(n, 'glare_type', 'BLOOM'))).upper()
            if t in ('BLOOM', 'FOG GLOW', 'FOG_GLOW'): c[0:3] = [fl(gi(n, 'Threshold', 1)), fl(gi(n, 'Strength', 1)), fl(gi(n, 'Size', .5))]
            elif t == 'STREAKS': c[3:8] = [fl(gi(n, 'Threshold', 1)), fl(gi(n, 'Strength', 1)), fl(gi(n, 'Streaks', 4)), fl(gi(n, 'Streaks Angle', 0)), fl(gi(n, 'Fade', .9))]
        elif n.bl_idname == 'CompositorNodeLensdist': c[8:10] = [fl(gi(n, 'Distortion', 0)), fl(gi(n, 'Dispersion', 0))]
    return c
LIGHTS, FR, shapes_moving = [], [], set()
GLOW = {}     # big flat glowing panels, which light the scene like lamps
def panel(o):
    """(size x, size y, matrix, colour) if this object is a flat panel that glows"""
    if o.type != 'MESH' or len(o.data.polygons) > 64 or not len(o.material_slots) or not o.material_slots[0].material: return None
    m = o.material_slots[0].material; out = output(m) if m.node_tree else None; e = shade(src(out.inputs['Surface']))['emit'] if out else (0, 0, 0)
    if max(e) < .5 or len(o.data.vertices) < 3: return None
    c = [Vector(b) for b in o.bound_box]; lo = [min(p[i] for p in c) for i in range(3)]; hi = [max(p[i] for p in c) for i in range(3)]; d = [hi[i] - lo[i] for i in range(3)]; ax = d.index(min(d)); u, v = [i for i in range(3) if i != ax]
    sc = o.matrix_world.to_scale(); w, h = d[u] * abs(sc[u]), d[v] * abs(sc[v])
    if d[ax] * abs(sc[ax]) > .05 * max(w, h) or w * h < 1e-4 or min(w, h) < .02 * max(w, h): return None
    R = o.matrix_world.to_3x3(); x, y = (R.col[u]).normalized(), (R.col[v]).normalized(); z = x.cross(y); mid = o.matrix_world @ Vector([(lo[i] + hi[i]) / 2 for i in range(3)])
    M = Matrix.Identity(4)
    for i in range(3): M[i][0], M[i][1], M[i][2], M[i][3] = x[i], y[i], z[i], mid[i]
    return w, h, M, e
LIVE = {}     # shapes that change while they move: a new shape whenever it really differs
def curves_of(d):
    a = d.animation_data.action if getattr(d, 'animation_data', None) else None
    if a is None: return []
    if hasattr(a, 'layers') and len(a.layers): return [f for l in a.layers for s in l.strips for c in s.channelbags for f in c.fcurves]
    return list(a.fcurves)
def simple_text(o):     # a changing text is made again every frame: fewer steps in its curves (only in memory)
    if o.type in ('FONT', 'CURVE') and len(getattr(o.data, 'body', '')) > 3: o.data.resolution_u = min(o.data.resolution_u, 4); o.data.bevel_resolution = min(o.data.bevel_resolution, 1); scn.frame_set(scn.frame_current, subframe=scn.frame_subframe)
def live_part(o):
    d = o.original.data
    if o.type != 'MESH' and not any(m.show_render for m in o.modifiers) and not getattr(d, 'shape_keys', None):      # text and curves: the numbers that move are enough
        if (c := curves_of(d)): t = scn.frame_current_final; return tuple(round(f.evaluate(t), 5) for f in c)
    me = o.to_mesh(); n = len(me.vertices) if me else 0; a = np.empty(n * 3, 'f4')
    if n: me.vertices.foreach_get('co', a)
    o.to_mesh_clear(); return hashlib.md5(np.round(a, 4).tobytes()).hexdigest()
def sample(t, store, live=True):
    scn.frame_set(int(math.floor(t)), subframe=t - math.floor(t)); dg = bpy.context.evaluated_depsgraph_get()
    for i in dg.object_instances:
        o = i.object; ty = o.type
        if ty == 'LIGHT':
            if i.show_self and not o.hide_render: store['lights'][(o.name, tuple(i.persistent_id)[:2] if i.is_instance else 0)] = (o.data, i.matrix_world.copy())
        elif ty in ('MESH', 'CURVE', 'SURFACE', 'META', 'FONT'):
            if o.hide_render or not i.show_self: continue
            if i.is_instance and i.parent and i.parent.name == o.name: continue      # Blender lists text and curves twice
            k = (i.parent.name, o.name, tuple(i.persistent_id)[:4]) if i.is_instance else o.name
            if k in LIVE: k = (k, live_part(o)) if live else LIVE[k]; LIVE[k[0]] = k
            if k not in KEY:
                m0 = o.material_slots[0].material if len(o.material_slots) else None; hz = haze_of(m0)
                if hz: KEY[k] = 'haze'
                else:
                    if not isinstance(k, tuple) or k[0] not in LIVE:
                        if moving_shape(o.original): simple_text(o.original); LIVE[k] = None; k2 = (k, live_part(o)); LIVE[k] = k2; k = k2
                    if k in KEY: [store['inst'].__setitem__(j, m34(i.matrix_world @ LOC[j])) for j in KEY[k]]; continue
                    pm = add_object(o); KEY[k] = list(range(len(INST), len(INST) + len(pm))); INST.extend((x[0], x[1]) for x in pm); LOC.extend(x[2] for x in pm)
            if KEY[k] == 'haze': store['haze'] = (haze_of(o.material_slots[0].material), i.matrix_world.copy(), [tuple(b) for b in o.bound_box]); continue
            m = i.matrix_world
            for j in KEY[k]: store['inst'][j] = m34(m @ LOC[j])
            if ty == 'MESH' and k not in GLOW: GLOW[k] = panel(o) is not None
            if GLOW.get(k) and (g := panel(o)): store['panels'][k] = g
    return dg
def read_frame(f):
    t = f0 + f * step; S = []
    for q in range(NS):
        s = dict(lights={}, inst={}, haze=None, panels={}); tt = t + (where[q] * shut if NS == 2 else 0); dg = sample(tt, s, q == 0); s['cam'] = scn.camera.evaluated_get(dg).matrix_world.copy(); S.append(s)
    if NS == 2 and shut: scn.frame_set(int(math.floor(t)), subframe=t - math.floor(t)); dg = bpy.context.evaluated_depsgraph_get()
    c = scn.camera.evaluated_get(dg).data; fr = c.view_frame(scene=scn); z = -fr[0].z if c.type != 'ORTHO' else 1.
    xs, ys = [v.x / z for v in fr], [v.y / z for v in fr]; asp = W / H; hx, hy = (max(xs) - min(xs)) / 2, (max(ys) - min(ys)) / 2
    fd = c.dof.focus_distance if not c.dof.focus_object else (c.dof.focus_object.evaluated_get(dg).matrix_world.translation - S[-1]['cam'].translation).length
    ap = c.lens * .001 / (2 * max(c.dof.aperture_fstop, .01)) if c.dof.use_dof and c.type != 'ORTHO' else 0.
    cam = []
    for s in (S if NS == 2 else S * 2): cam += [s['cam'][i][j] for i in range(4) for j in range(4)]
    cam += [hx, hy, (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, fd, ap, c.clip_start, c.clip_end, 1. if c.type == 'ORTHO' else 0., 0, 0, 0, 0, 0, 0, 0]
    hz = [0.] * 24; h = S[-1]['haze'] or S[0]['haze']
    if h and h[0][0] > 0:
        inv = h[1].inverted(); lo = [min(b[i] for b in h[2]) for i in range(3)]; hi = [max(b[i] for b in h[2]) for i in range(3)]; hz = [*h[0], *m34(inv), *lo, *hi, 0]
    li = []
    for k, (d, m) in S[-1]['lights'].items():
        if k not in LIGHTS: LIGHTS.append(k)
        e = d.energy * 2 ** getattr(d, 'exposure', 0); rec = [0.] * 32; rec[0] = {'POINT': 1, 'SUN': 2, 'SPOT': 3, 'AREA': 4}[d.type]; rec[1:4] = [e * x for x in d.color]
        if d.type == 'AREA': rec[4:6] = [d.size, d.size_y if d.shape in ('RECTANGLE', 'ELLIPSE') else d.size]; rec[11] = 1. if d.shape in ('DISK', 'ELLIPSE') else 0.
        else: rec[10] = getattr(d, 'shadow_soft_size', 0.)
        if d.type == 'SPOT': rec[8:10] = [math.cos(d.spot_size / 2), d.spot_blend]
        rec[6:8] = [d.diffuse_factor, d.specular_factor]; rec[12] = d.volume_factor; rec[13] = 1. if d.use_shadow else 0.; rec[16:28] = m34(m); li.append((LIGHTS.index(k), rec))
    for k, (w, h, M, e) in S[-1]['panels'].items():     # it shines both ways: use the side towards what the camera looks at
        if k not in LIGHTS: LIGHTS.append(k)
        at = S[-1]['cam'] @ Vector((0, 0, -max(fd if ap else 5, 1)))
        if (at - M.translation).dot(M.col[2].to_3d()) > 0: M = M.copy(); M.col[0] = -M.col[0]; M.col[2] = -M.col[2]
        rec = [0.] * 32; rec[0] = 4; rec[1:4] = [x * w * h * math.pi for x in e]; rec[4:8] = [w, h, 1, 1]; rec[13] = 1; rec[16:28] = m34(M); li.append((LIGHTS.index(k), rec))
    FR.append((cam, comp(), hz, li, S, [mat_row(n, dg) for n in MATS]))
view = 3 if LOOK is not None else {'Standard': 0, 'Raw': 2, 'AgX': 1, 'Filmic': 1, 'Filmic Log': 1}.get(scn.view_settings.view_transform, 1)
if LIVE: notes.add(f'{len(LIVE)} objects change shape while they move; they get a new shape every frame, without motion blur inside the shape')

# ---------------------------------------------------------------- write
T1 = time.time()
for OUT, fa, fb in PIECES:
    FR.clear(); NF = fb - fa; tp = time.time()
    for f in range(fa, fb): read_frame(f)
    T2 = time.time(); dg = bpy.context.evaluated_depsgraph_get(); lastmats = [mat_row(n, dg) for n in MATS]; NM, NL, NI = len(MATS), max(len(LIGHTS), 1), len(INST)
    with open(OUT + '.tmp', 'wb') as o:
        o.write(b'PIFILM1\0'); o.write(struct.pack('<16i', W, H, round(fps * 1000), 1000, NF, NS, len(PARTS), NI, NM, NL, len(TEX), 64, 32, view, 0, 0)); o.write(struct.pack('<4f', 2 ** scn.view_settings.exposure, scn.view_settings.gamma, 0, 0))
        ENV.astype('<f4').tofile(o)
        if LOOK is not None: LOOK.tofile(o)
        for i in TEX:
            w, h = i.size; a = np.empty(w * h * 4, 'f4'); i.pixels.foreach_get(a); a = a.reshape(h, w, 4); k = max(1, max(w, h) // 2048 + (max(w, h) % 2048 > 0) if max(w, h) > 2048 else 1); a = a[::k, ::k]
            o.write(struct.pack('<2i', a.shape[1], a.shape[0])); (np.clip(a, 0, 1) * 255 + .5).astype('u1').tofile(o)
        for p, n, u, x in PARTS: o.write(struct.pack('<2i', len(p), len(x))); p.astype('<f4').tofile(o); n.astype('<f4').tofile(o); u.astype('<f4').tofile(o); x.astype('<u4').tofile(o)
        np.array(INST, '<i4').tofile(o)
        for cam, co, hz, li, S, mats in FR:
            L = np.zeros((NL, 32), '<f4'); I = np.zeros((NI, 25), '<f4'); M = np.array(mats + lastmats[len(mats):], '<f4')
            for k, rec in li: L[k] = rec
            a, b = S[0]['inst'], S[-1]['inst']
            for j in set(a) | set(b): I[j, 0] = 1; I[j, 1:13] = a.get(j) or b[j]; I[j, 13:25] = b.get(j) or a[j]
            np.array(cam + co + hz, '<f4').tofile(o); M.tofile(o); L.tofile(o); I.tofile(o)
    os.rename(OUT + '.tmp', OUT)
    print(f'PIFILM {NF} frames at {fps:g} a second, {W}x{H}, {NI} objects from {len(PARTS)} shapes, {sum(len(PARTS[p][3]) // 3 for p, _ in INST)} triangles, {len(LIGHTS)} lights, {NM} materials, {len(TEX)} pictures; ready after {T1 - T0:.1f} s, reading {T2 - tp:.1f} s, writing {time.time() - T2:.1f} s', flush=True)
for n in sorted(notes): print('PIFILM note:', n)
