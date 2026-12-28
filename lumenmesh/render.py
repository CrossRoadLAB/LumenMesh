"""Renderer OpenGL (moderngl): scene shader originali, media, mapping forme.

Un Renderer per ogni contesto GL (anteprima + una per ogni uscita).
Per ogni uscita: ogni sorgente usata viene disegnata una volta in un FBO,
poi le forme la "ritagliano" (o la deformano se 'Adatta alla forma').
"""
from __future__ import annotations

import math

import moderngl
import numpy as np

from .model import MEDIA_BASE

VS_QUAD = """#version 330
in vec2 a; out vec2 uv;
void main(){ uv = a*.5+.5; gl_Position = vec4(a,0.,1.); }"""

# stessi shader della versione Electron (GLSL 330)
FS_SCENE = """#version 330
uniform vec2 r; uniform float t,b,m,beat,hue,inten; uniform int s;
out vec4 fragColor;
vec3 pal(float x){return .5+.5*cos(6.28318*(x+vec3(0.,.33,.67)+hue));}
void main(){
 vec2 p=(gl_FragCoord.xy-.5*r)/r.y; vec3 c=vec3(0.);
 if(s==0){ p*=3.; float v=sin(p.x*1.5+t)+sin(p.y*2.+t*1.3)+sin((p.x+p.y)*1.2+t*.7)+sin(length(p)*2.-t*2.-b*4.);
   c=pal(v*.25+m*.5)*(.55+.6*beat); }
 else if(s==1){ float d=length(p)+.001,a=atan(p.y,p.x),z=1./d;
   c=pal(z*.12+t*.1)*smoothstep(0.,.25,d)*(.45+.55*sin(z*4.+a*3.-t*3.-b*6.))*(.7+beat); }
 else if(s==2){ float d=length(p),v=sin(d*22.-t*4.-b*10.);
   c=pal(d*.6+t*.05)*smoothstep(.55,.0,abs(v)-.2+.35*beat)*(1.2-d); }
 else if(s==3){ p*=1.6; float a=0.; for(int i=0;i<6;i++){p=abs(p)/max(dot(p,p),.05)-.75-.12*m+.02*sin(t*.3);a+=length(p);}
   c=pal(a*.08+t*.04)*clamp(a*.12,0.,1.5)*(.6+.7*beat); }
 else { p*=2.; for(int i=0;i<3;i++){p+=.5*vec2(sin(p.y*2.+t+b*2.),cos(p.x*2.-t));}
   float v=length(p); c=pal(v*.35+m*.3)*(.5+.5*sin(v*6.-t*2.))*(.7+.5*beat); }
 fragColor=vec4(max(c*inten,0.),1.);}"""

# media: adattamento riempi/intero, hue-rotate e luminosità come il filtro CSS originale
FS_MEDIA = """#version 330
uniform sampler2D tex; uniform vec2 r, ts; uniform int cover; uniform float br, hr;
in vec2 uv; out vec4 fragColor;
void main(){
 vec2 q = uv*r;
 float k = cover==1 ? max(r.x/ts.x, r.y/ts.y) : min(r.x/ts.x, r.y/ts.y);
 vec2 d = ts*k, o = (r-d)*.5, tc = (q-o)/d;
 if(tc.x<0.||tc.y<0.||tc.x>1.||tc.y>1.){ fragColor=vec4(0.,0.,0.,1.); return; }
 vec3 c = texture(tex, vec2(tc.x, 1.-tc.y)).rgb;
 float cs=cos(hr), sn=sin(hr);
 mat3 M = mat3(
  .213+cs*.787-sn*.213, .213-cs*.213+sn*.143, .213-cs*.213-sn*.787,
  .715-cs*.715-sn*.715, .715+cs*.285+sn*.140, .715-cs*.715+sn*.715,
  .072-cs*.072+sn*.928, .072-cs*.072-sn*.283, .072+cs*.928+sn*.072);
 fragColor = vec4(clamp(M*c,0.,1.)*br, 1.);
}"""

VS_SHAPE = """#version 330
in vec2 in_pos; in vec2 in_uv; out vec2 v;
void main(){ v = in_uv; gl_Position = vec4(in_pos.x*2.-1., 1.-in_pos.y*2., 0., 1.); }"""
FS_SHAPE = """#version 330
uniform sampler2D src; in vec2 v; out vec4 fragColor;
void main(){ fragColor = vec4(texture(src, vec2(v.x, 1.-v.y)).rgb, 1.); }"""

FULL = np.array([0, 0, 0, 0, 1, 0, 1, 0, 0, 1, 0, 1, 1, 0, 1, 0, 1, 1, 1, 1, 0, 1, 0, 1], "f4")


# ------------------------------------------------------------------ mesh
def _bil(P, u, v):
    P = np.asarray(P, "f4")
    a = (1 - u)[..., None] * P[0] + u[..., None] * P[1]
    c = (1 - u)[..., None] * P[3] + u[..., None] * P[2]
    return (1 - v)[..., None] * a + v[..., None] * c


def _quad_mesh(P, fit, N=16):
    g = np.linspace(0, 1, N + 1, dtype="f4")
    u, v = np.meshgrid(g, g)                       # [riga=v, col=u]
    pos = _bil(P, u, v)
    uv = np.stack([u, v], -1) if fit else pos
    i, j = np.meshgrid(np.arange(N), np.arange(N), indexing="ij")
    i, j = i.ravel(), j.ravel()
    tris = np.stack([
        np.stack([i, j], -1), np.stack([i, j + 1], -1), np.stack([i + 1, j], -1),
        np.stack([i, j + 1], -1), np.stack([i + 1, j + 1], -1), np.stack([i + 1, j], -1),
    ], 1).reshape(-1, 2)
    return np.concatenate([pos[tris[:, 0], tris[:, 1]], uv[tris[:, 0], tris[:, 1]]], 1)


def _tri_mesh(P, fit):
    pos = np.asarray(P, "f4")
    uv = np.array([[0.5, 0], [1, 1], [0, 1]], "f4") if fit else pos
    return np.concatenate([pos, uv], 1)


def _ell_mesh(P, fit, seg=72, rings=10):
    th = np.linspace(0, 2 * math.pi, seg + 1, dtype="f4")
    rr = np.linspace(0, 1, rings + 1, dtype="f4")
    R, T = np.meshgrid(rr, th, indexing="ij")
    u, v = 0.5 + 0.5 * R * np.cos(T), 0.5 + 0.5 * R * np.sin(T)
    pos = _bil(P, u, v)
    uv = np.stack([u, v], -1) if fit else pos
    i, j = np.meshgrid(np.arange(rings), np.arange(seg), indexing="ij")
    i, j = i.ravel(), j.ravel()
    tris = np.stack([
        np.stack([i, j], -1), np.stack([i + 1, j], -1), np.stack([i + 1, j + 1], -1),
        np.stack([i, j], -1), np.stack([i + 1, j + 1], -1), np.stack([i, j + 1], -1),
    ], 1).reshape(-1, 2)
    return np.concatenate([pos[tris[:, 0], tris[:, 1]], uv[tris[:, 0], tris[:, 1]]], 1)


def shape_mesh(s):
    fit = bool(s.get("fit"))
    if s["type"] == "tri":
        return _tri_mesh(s["pts"], fit)
    if s["type"] == "ell":
        return _ell_mesh(s["pts"], fit)
    return _quad_mesh(s["pts"], fit)


# ------------------------------------------------------------------ renderer
class Renderer:
    def __init__(self, ctx: moderngl.Context):
        self.ctx = ctx
        self.p_scene = ctx.program(vertex_shader=VS_QUAD, fragment_shader=FS_SCENE)
        self.p_media = ctx.program(vertex_shader=VS_QUAD, fragment_shader=FS_MEDIA)
        self.p_shape = ctx.program(vertex_shader=VS_SHAPE, fragment_shader=FS_SHAPE)
        quad = ctx.buffer(np.array([-1, -1, 1, -1, -1, 1, 1, 1], "f4"))
        self.vao_scene = ctx.vertex_array(self.p_scene, [(quad, "2f", "a")])
        self.vao_media = ctx.vertex_array(self.p_media, [(quad, "2f", "a")])
        self.cap = 1 << 20
        self.sbuf = ctx.buffer(reserve=self.cap, dynamic=True)
        self.vao_shape = ctx.vertex_array(self.p_shape, [(self.sbuf, "2f 2f", "in_pos", "in_uv")])
        self.fbos = []
        self.tex = {}      # media id → [texture, seq]
        self._mesh = {}    # cache geometria

    @staticmethod
    def _set(prog, name, val):
        if name in prog:
            prog[name].value = val

    def _fbo(self, i, w, h):
        while len(self.fbos) <= i:
            self.fbos.append(None)
        f = self.fbos[i]
        if f is None or f.size != (w, h):
            if f is not None:
                f.color_attachments[0].release()
                f.release()
            t = self.ctx.texture((w, h), 3)
            t.filter = (moderngl.LINEAR, moderngl.LINEAR)
            t.repeat_x = t.repeat_y = False
            f = self.ctx.framebuffer(color_attachments=[t])
            self.fbos[i] = f
        return f

    def _media_tex(self, mid, frame, seq):
        h, w = frame.shape[:2]
        e = self.tex.get(mid)
        if e is None or e[0].size != (w, h):
            if e is not None:
                e[0].release()
            t = self.ctx.texture((w, h), 3, alignment=1)
            t.filter = (moderngl.LINEAR, moderngl.LINEAR)
            t.repeat_x = t.repeat_y = False
            e = self.tex[mid] = [t, -1]
        if e[1] != seq:
            e[0].write(np.ascontiguousarray(frame))
            e[1] = seq
        return e[0]

    def _draw_source(self, sc, eng, lib, cover, w, h):
        if sc < 0:                      # ingresso vuoto
            self.ctx.clear(0, 0, 0)
            return
        if sc >= MEDIA_BASE:
            src = lib.get(sc - MEDIA_BASE)
            frame, seq = src.snapshot() if src else (None, 0)
            if frame is None:
                self.ctx.clear(0, 0, 0)
                return
            tex = self._media_tex(sc - MEDIA_BASE, frame, seq)
            tex.use(0)
            p = self.p_media
            self._set(p, "tex", 0)
            self._set(p, "r", (float(w), float(h)))
            self._set(p, "ts", (float(tex.size[0]), float(tex.size[1])))
            self._set(p, "cover", 1 if cover else 0)
            self._set(p, "br", eng.media_br)
            self._set(p, "hr", eng.media_hr)
            self.vao_media.render(moderngl.TRIANGLE_STRIP)
        else:
            p = self.p_scene
            self._set(p, "r", (float(w), float(h)))
            for k, v in (("t", eng.T), ("b", eng.bass), ("m", eng.mid), ("beat", eng.beat),
                         ("hue", eng.hue), ("inten", eng.inten)):
                self._set(p, k, float(v))
            self._set(p, "s", int(sc))
            self.vao_scene.render(moderngl.TRIANGLE_STRIP)

    def _geom(self, s):
        key = (s["type"], bool(s.get("fit")), tuple(tuple(q) for q in s["pts"]))
        m = self._mesh.get(key)
        if m is None:
            if len(self._mesh) > 256:
                self._mesh.clear()
            m = self._mesh[key] = shape_mesh(s)
        return m

    def render(self, state, out, eng, lib, target, w, h):
        ctx = self.ctx
        shapes = state.shapes(out)
        cover = out.fit != "contain"
        used = []
        for s in (shapes or [None]):
            sc = state.scene_of(out, s)
            if sc not in used:
                used.append(sc)
        for idx, sc in enumerate(used):
            fb = self._fbo(idx, w, h)
            fb.use()
            ctx.viewport = (0, 0, w, h)
            self._draw_source(sc, eng, lib, cover, w, h)
        target.use()
        ctx.viewport = (0, 0, w, h)
        ctx.clear(0, 0, 0, 1)
        for idx, sc in enumerate(used):
            if shapes:
                parts = [self._geom(s) for s in shapes if state.scene_of(out, s) == sc]
                data = np.concatenate(parts).astype("f4") if parts else None
            else:
                data = FULL.reshape(-1, 4)
            if data is None or not len(data):
                continue
            nbytes = data.nbytes
            if nbytes > self.cap:
                while self.cap < nbytes:
                    self.cap *= 2
                self.sbuf.orphan(self.cap)
            self.sbuf.orphan(self.cap)
            self.sbuf.write(data.tobytes())
            self.fbos[idx].color_attachments[0].use(0)
            self._set(self.p_shape, "src", 0)
            self.vao_shape.render(moderngl.TRIANGLES, vertices=len(data))
