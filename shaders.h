/* shaders.h - everything the graphics chip runs. GLSL ES 3.10 */
#define HEAD "#version 310 es\nprecision highp float; precision highp int; precision highp sampler2D; precision highp sampler2DShadow;\n"
static const char *VS_SCENE = HEAD
"layout(location=0) in vec3 p; layout(location=1) in vec4 n; layout(location=2) in vec2 uv; layout(location=3) in vec4 m0; layout(location=4) in vec4 m1; layout(location=5) in vec4 m2; layout(location=6) in vec4 m3; layout(location=7) in vec4 c0; layout(location=8) in vec4 c1; layout(location=9) in vec4 c2;\n"
"invariant gl_Position; uniform mat4 VP, CVP; out vec4 lc; layout(std140,binding=0) uniform Mats { vec4 M[1024]; };\n"
"out vec3 wp; out vec3 wn; out vec2 tc; out float wipe; flat out int mi;\n"
"void main(){ vec4 q=vec4(p,1.); wp=vec3(dot(m0,q),dot(m1,q),dot(m2,q)); vec3 a=vec3(m0.x,m1.x,m2.x),b=vec3(m0.y,m1.y,m2.y),c=vec3(m0.z,m1.z,m2.z);\n"
" vec3 bc=cross(b,c); wn=(bc*n.x+cross(c,a)*n.y+cross(a,b)*n.z)*(dot(a,bc)<0.?-1.:1.); mi=int(m3.x)*4; tc=uv; vec4 w=M[mi+3];\n"
" wipe = w.x<-.5 ? 1. : ((w.x<.5?p.x:w.x<1.5?p.y:p.z)-w.y-w.z)/max(w.w-w.z,1e-6); gl_Position=VP*vec4(wp,1.); lc=CVP*vec4(dot(c0,q),dot(c1,q),dot(c2,q),1.); }\n";
static const char *FS_DEPTH = HEAD "in float wipe; uniform float rnd; void main(){ if(wipe<rnd) discard; }\n";
static const char *FS_SCENE =   /* HEAD, #define NA NP REFL FLOOR TEX REUSE come first */
"#define MIRROR vec2 ru=gl_FragCoord.xy*scr; float dw=distance(eye,wp); vec4 r0=textureLod(refl,ru,0.); float sr=ro*ro*1.4*min(r0.a,30.)/max(dw,.1); float an=6.2831853*fract(ign(gl_FragCoord.xy)+rj.x), rr=sqrt(fract(ign(gl_FragCoord.yx+31.)+rj.y)); vec4 r1=textureLod(refl,ru+vec2(cos(an),sin(an)*1.6)*rr*sr*.5,0.);\n"
"in vec3 wp; in vec3 wn; in vec2 tc; in float wipe; flat in int mi; layout(location=0) out vec4 o;\n"
"layout(std140,binding=0) uniform Mats { vec4 M[1024]; };\n"
"uniform vec3 eye; uniform vec4 clip; uniform float rnd; uniform vec4 SH[9]; uniform sampler2D ltc1, ltc2, env, tex, refl; uniform vec2 scr; uniform vec2 rj;\n"
"#if NA>0\n uniform vec3 AP[NA*4]; uniform vec4 AC[NA]; uniform vec2 AF[NA];\n#endif\n"
"#if NP>0\n uniform vec4 PP[NP]; uniform vec4 PC[NP]; uniform vec4 PD[NP]; uniform vec2 PF[NP]; uniform float PB[NP];\n#endif\n"
"#if NS>0\n uniform mat4 SM[NS]; uniform sampler2DShadow shm; uniform int SL[NS]; uniform float shb;\n#endif\n"
"#ifdef REUSE\n in vec4 lc; uniform sampler2D lit, litd; uniform vec2 zz; uniform vec4 LH[9];\n#endif\n#ifdef UP\n uniform sampler2D hlit, hlitd; uniform vec2 hs, zz; uniform vec4 LH[9];\n#endif\n#ifdef HALF\n uniform sampler2D flit; uniform vec2 fscr;\n#endif\n"
"float ign(vec2 p){ return fract(52.9829189*fract(dot(p,vec2(.06711056,.00583715)))); }\n"
"vec3 ed(vec3 a, vec3 b){ float x=dot(a,b),y=abs(x),A=.8543985+(.4965155+.0145206*y)*y,B=3.4175940+(4.1616724+y)*y,v=A/B; return cross(a,b)*(x>0.?v:.5*inversesqrt(max(1.-x*x,1e-7))-v); }\n"
"float ff(vec3 a,vec3 b,vec3 c,vec3 d){ a=normalize(a);b=normalize(b);c=normalize(c);d=normalize(d); vec3 f=ed(a,b)+ed(b,c)+ed(c,d)+ed(d,a); float l=length(f); return max((l*l+f.z)/(l+1.),0.); }\n"
"vec3 sky(vec3 d,float lod){ return textureLod(env,vec2(atan(d.y,d.x)*.15915494+.5,asin(clamp(d.z,-1.,1.))*.31830989+.5),lod).rgb; }\n"
"void main(){\n"
"#ifdef REFL\n if(dot(vec4(wp,1.),clip)<0.) discard;\n#endif\n"
" vec4 b=M[mi], e=M[mi+1], k=M[mi+2]; float a=b.a;\n"
"#ifdef TEX\n vec4 t=texture(tex,tc); b.rgb*=t.rgb; a*=t.a;\n#endif\n"
" a*=clamp(wipe,0.,1.);\n#ifdef REUSE\n#ifndef OPAQUE\n if(a<.999 && a<=fract(ign(gl_FragCoord.xy)+rnd)) discard;\n#endif\n#elif !defined(OPAQUE)\n if(a<.5) discard;\n#endif\n"
"#ifdef UP\n { vec3 N=normalize(wn); if(dot(N,normalize(eye-wp))<-.12) N=-N; float w=1./gl_FragCoord.w, t=w*.004+.003+2.5*fwidth(w), d=dot(N,vec3(1.37,2.71,4.13)); vec2 u=gl_FragCoord.xy*hs; vec4 z=zz.y/(textureGather(hlitd,u,0)*2.-1.+zz.x)-w, n=textureGather(hlit,u,3)-d; vec4 q=abs(z)/t+abs(n)*8.; if(all(lessThan(q,vec4(1.2)))){ o=vec4(textureLod(hlit,u,0.).rgb,1.); return; }\n"
"   ivec2 p=ivec2(floor(gl_FragCoord.xy*.5-.5)); float m=min(min(q.x,q.y),min(q.z,q.w)); ivec2 h=m==q.x?ivec2(0,1):m==q.y?ivec2(1,1):m==q.z?ivec2(1,0):ivec2(0,0);\n"
"   if(m>=4.){ q=abs(z)/t; m=min(min(q.x,q.y),min(q.z,q.w)); h=m==q.x?ivec2(0,1):m==q.y?ivec2(1,1):m==q.z?ivec2(1,0):ivec2(0,0); }\n"
"   if(m<4.){ o=vec4(texelFetch(hlit,clamp(p+h,ivec2(0),textureSize(hlit,0)-1),0).rgb,1.); return; }\n"
"   vec3 ir=LH[0].rgb+LH[1].rgb*N.y+LH[2].rgb*N.z+LH[3].rgb*N.x+LH[4].rgb*(N.x*N.y)+LH[5].rgb*(N.y*N.z)+LH[6].rgb*(3.*N.z*N.z-1.)+LH[7].rgb*(N.x*N.z)+LH[8].rgb*(N.x*N.x-N.y*N.y); o=vec4(e.rgb+max(ir,LH[0].rgb*.25)*mix(b.rgb,b.rgb*.6,k.x),1.); return; }\n#endif\n"
"#ifdef REUSE\n if(lc.w>0.){ vec3 q=lc.xyz/lc.w*.5+.5; if(all(greaterThan(q.xy,vec2(0.)))&&all(lessThan(q.xy,vec2(1.)))){ float z=zz.y/(textureLod(litd,q.xy,0.).r*2.-1.+zz.x); if(abs(z-lc.w)<lc.w*.004+.004+1.5*fwidth(lc.w)){ vec4 r=textureLod(lit,q.xy,0.); o=r;\n"
"#ifdef FLOOR\n  vec3 V=normalize(eye-wp), N=normalize(wn); float nv=clamp(abs(dot(N,V)),1e-3,1.), ro=clamp(e.a,.03,1.); vec3 f0=mix(vec3(.08*k.y),b.rgb,k.x); vec4 t2=textureLod(ltc2,vec2(ro,sqrt(1.-nv))*(63./64.)+.5/64.,0.); MIRROR o.rgb+=(f0*t2.x+(1.-f0)*(k.x>.5?1.:min(1.,k.y*2.))*t2.y)*r1.rgb;\n#endif\n  return; } } }\n#endif\n"
"#ifdef HALF\n o=vec4(textureLod(flit,gl_FragCoord.xy*fscr,0.).rgb,1.); return;\n#endif\n"
"#ifdef REUSE\n { vec3 V=normalize(eye-wp), N=normalize(wn); if(dot(N,V)<-.12) N=-N; vec3 ir=LH[0].rgb+LH[1].rgb*N.y+LH[2].rgb*N.z+LH[3].rgb*N.x+LH[4].rgb*(N.x*N.y)+LH[5].rgb*(N.y*N.z)+LH[6].rgb*(3.*N.z*N.z-1.)+LH[7].rgb*(N.x*N.z)+LH[8].rgb*(N.x*N.x-N.y*N.y);\n"
"  vec3 c=e.rgb+max(ir,LH[0].rgb*.25)*mix(b.rgb,b.rgb*.6,k.x);\n"
"#ifdef REFL\n  o=vec4(c,max(dot(vec4(wp,1.),clip),0.)*2.);\n#else\n  o=vec4(c,1.);\n#endif\n }\n#else\n"
" vec3 V=normalize(eye-wp), N=normalize(wn); if(dot(N,V)<-.12) N=-N; float nv=clamp(dot(N,V),1e-3,1.), ro=clamp(e.a,.03,1.);\n"
" vec3 dif=b.rgb*(1.-k.x), f0=mix(vec3(.08*k.y),b.rgb,k.x), c=e.rgb;\n"
" vec2 lu=vec2(ro,sqrt(1.-nv))*(63./64.)+.5/64.; vec4 t1=textureLod(ltc1,lu,0.), t2=textureLod(ltc2,lu,0.); vec3 sp=f0*t2.x+(1.-f0)*(k.x>.5?1.:min(1.,k.y*2.))*t2.y;\n"
" float dm=max(dif.r,max(dif.g,dif.b))>.004?1.:0.; vec3 T=normalize(V-N*dot(V,N)); mat3 fr=transpose(mat3(T,-cross(N,T),N)); mat3 mi3=mat3(vec3(t1.x,0.,t1.y),vec3(0.,1.,0.),vec3(t1.z,0.,t1.w))*fr;\n"
"#if NS>0\n float vis[NS]; for(int i=0;i<NS;i++){ vec4 s=SM[i]*vec4(wp+N*shb,1.); vec3 q=s.xyz/s.w*.5+.5; vis[i]= (s.w<=0.||any(lessThan(q.xy,vec2(0.)))||any(greaterThan(q.xy,vec2(1.)))) ? 1. : .5*(texture(shm,vec3((q.xy+vec2(.0008,.0004)+vec2(float(i&3),float(i>>2)))*vec2(.25,.5),q.z-.0006))+texture(shm,vec3((q.xy-vec2(.0008,.0004)+vec2(float(i&3),float(i>>2)))*vec2(.25,.5),q.z-.0006))); }\n#endif\n"
"#if NA>0\n for(int i=0;i<NA;i++){ vec3 p0=AP[i*4]-wp,p1=AP[i*4+1]-wp,p2=AP[i*4+2]-wp,p3=AP[i*4+3]-wp; if(dot(cross(p1-p0,p3-p0),p0)>0.) continue; if(dot(N,p0)<0.&&dot(N,p1)<0.&&dot(N,p2)<0.&&dot(N,p3)<0.) continue; float sh=1.;\n"
"#if NS>0\n  float sc=0.,sn=0.; for(int j=0;j<NS;j++) if(SL[j]==i){ sc+=vis[j]; sn+=1.; } if(sn>0.) sh=sc/sn;\n#endif\n"
"  if(AF[i].x*dm>0.) c+=dif*AC[i].rgb*(AF[i].x*sh*ff(fr*p0,fr*p1,fr*p2,fr*p3)); if(AF[i].y>0.) c+=sp*AC[i].rgb*(AF[i].y*sh*ff(mi3*p0,mi3*p1,mi3*p2,mi3*p3)); }\n#endif\n"
"#if NP>0\n for(int i=0;i<NP;i++){ vec3 L=PP[i].w>.5 ? PP[i].xyz-wp : PP[i].xyz; float d2=PP[i].w>.5?dot(L,L):1.; L/=sqrt(dot(L,L)); float nl=dot(N,L); if(nl<=0.) continue;\n"
"#if NS>0\n  float sc=0.,sn=0.; for(int j=0;j<NS;j++) if(SL[j]==NA+i){ sc+=vis[j]; sn+=1.; } if(sn>0.) nl*=sc/sn; if(nl<=0.) continue;\n#endif\n"
"  float at=1./max(d2,1e-4); if(PD[i].w>-1.5){ float cs=dot(-L,PD[i].xyz); float z=(cs-PD[i].w)/max((1.-PD[i].w)*max(PB[i],.001),1e-5); at*=smoothstep(0.,1.,clamp(z,0.,1.)); }\n"
"  vec3 Hh=normalize(L+V); float nh=max(dot(N,Hh),0.), vh=max(dot(V,Hh),0.), al=max(ro*ro,.002), a2=al*al, dn=nh*nh*(a2-1.)+1.; float D=a2/(3.14159265*dn*dn), G=.5/(nl*sqrt(nv*nv*(1.-a2)+a2)+nv*sqrt(nl*nl*(1.-a2)+a2)); vec3 F=f0+(1.-f0)*pow(1.-vh,5.);\n"
"  c+=PC[i].rgb*(at*nl)*(dif*(PF[i].x*.31830989)+F*(D*G*PF[i].y)); }\n#endif\n"
" vec3 ir=SH[0].rgb+SH[1].rgb*N.y+SH[2].rgb*N.z+SH[3].rgb*N.x+SH[4].rgb*(N.x*N.y)+SH[5].rgb*(N.y*N.z)+SH[6].rgb*(3.*N.z*N.z-1.)+SH[7].rgb*(N.x*N.z)+SH[8].rgb*(N.x*N.x-N.y*N.y); c+=dif*max(ir,0.);\n"
"#ifdef FLOOR\n"
"#else\n c+=sp*sky(reflect(-V,N),ro*5.);\n#endif\n"
"#ifdef REFL\n o=vec4(min(c,vec3(200.)),max(dot(vec4(wp,1.),clip),0.)*2.);\n#else\n#ifdef HLIT\n o=vec4(min(c,vec3(200.)),dot(N,vec3(1.37,2.71,4.13)));\n#else\n o=vec4(min(c,vec3(200.)),1.);\n#endif\n#endif\n#endif\n}\n";
static const char *VS_FULL = HEAD "out vec2 uv; void main(){ vec2 p=vec2(float((gl_VertexID<<1)&2),float(gl_VertexID&2)); uv=p; gl_Position=vec4(p*2.-1.,1.,1.); }\n";
static const char *FS_SKY = HEAD "in vec2 uv; layout(location=0) out vec4 o; uniform mat4 iVP; uniform vec3 eye; uniform sampler2D env; void main(){ vec4 p=iVP*vec4(uv*2.-1.,1.,1.); vec3 d=normalize(p.xyz/p.w-eye); o=vec4(textureLod(env,vec2(atan(d.y,d.x)*.15915494+.5,asin(clamp(d.z,-1.,1.))*.31830989+.5),0.).rgb,100.); }\n";
static const char *FS_HAZE = HEAD
"in vec2 uv; layout(location=0) out vec4 o; uniform mat4 iVP; uniform vec3 eye; uniform sampler2D dep; uniform sampler2DShadow sh; uniform mat4 SM; uniform vec4 hz; uniform float an; uniform vec4 b0,b1,b2; uniform vec3 lo,hi; uniform vec3 lp; uniform vec4 lc; uniform vec4 ld; uniform float lb; uniform float rnd; uniform float two; uniform vec2 px;\n"
"float ign(vec2 p){ return fract(52.9829189*fract(dot(p,vec2(.06711056,.00583715)))); }\n"
"const int B[16]=int[16](0,8,2,10,12,4,14,6,3,11,1,9,15,7,13,5);\n"
"void main(){ float z=textureLod(dep,uv,0.).r; vec4 p=iVP*vec4(uv*2.-1.,z*2.-1.,1.); vec3 e=p.xyz/p.w, d=e-eye; float L=length(d); d/=L;\n"
" vec3 oo=vec3(dot(b0,vec4(eye,1.)),dot(b1,vec4(eye,1.)),dot(b2,vec4(eye,1.))), od=vec3(dot(b0.xyz,d),dot(b1.xyz,d),dot(b2.xyz,d)); vec3 iv=1./(od+vec3(equal(od,vec3(0.)))*1e-6), t0=(lo-oo)*iv, t1=(hi-oo)*iv, mn=min(t0,t1), mx=max(t0,t1);\n"
" float a=max(max(mn.x,mn.y),max(mn.z,0.)), b=min(min(mx.x,mx.y),min(mx.z,L)); if(b<=a){ o=vec4(0.,0.,0.,1.); return; } float st=(b-a)/float(STEPS), j=(float(B[(int(gl_FragCoord.x)&3)+(int(gl_FragCoord.y)&3)*4])+.5)/16.; vec3 s=vec3(0.);\n"
" if(lc.r+lc.g+lc.b>0.) for(int i=0;i<STEPS;i++){ float t=a+(float(i)+j)*st; vec3 q=eye+d*t, l=lp-q; float d2=max(dot(l,l),.01); l*=inversesqrt(d2); float cs=dot(-l,ld.xyz); float w=smoothstep(0.,1.,clamp((cs-ld.w)/max((1.-ld.w)*max(lb,.001),1e-5),0.,1.)); if(w<=0.) continue;\n"
"  vec4 g=SM*vec4(q,1.); vec3 u=g.xyz/g.w*.5+.5; w*=texture(sh,vec3((clamp(u.x,.002,.998)+3.)*.25,(clamp(u.y,.002,.998)+1.)*.5,u.z-.0005)); float mu=dot(d,-l); float ph=(1.-an*an)/(12.5663706*pow(max(1.+an*an-2.*an*mu,1e-3),1.5)); s+=lc.rgb*(w*ph/d2*exp(-hz.x*(t-a))); }\n"
" o=vec4(s*st*hz.x*hz.yzw,exp(-hz.x*(b-a))); }\n";
static const char *FS_BOX = HEAD "in vec2 uv; layout(location=0) out vec4 o; uniform sampler2D a; uniform vec2 px; void main(){ vec4 c=vec4(0.); for(int y=0;y<2;y++) for(int x=0;x<2;x++) c+=textureLod(a,uv+(vec2(float(x),float(y))*2.-.5)*px,0.); o=c*.25; }\n";
static const char *FS_ADD = HEAD "in vec2 uv; layout(location=0) out vec4 o; uniform sampler2D c0,c1,c2,c3; uniform int n; void main(){ vec3 c=textureLod(c0,uv,0.).rgb; if(n>1) c+=textureLod(c1,uv,0.).rgb; if(n>2) c+=textureLod(c2,uv,0.).rgb; if(n>3) c+=textureLod(c3,uv,0.).rgb; o=vec4(c,1.); }\n";
/* one picture out of the sum of moments, the haze, the glow and the streaks */
static const char *FS_MIX = HEAD "in vec2 uv; layout(location=0) out vec4 o; uniform sampler2D a,haz,bl,s0,s1; uniform float k; uniform vec4 g; void main(){ vec3 c=textureLod(a,uv,0.).rgb*k; if(g.x>0.) c+=textureLod(bl,uv,0.).rgb*g.x; if(g.y>0.) c+=(textureLod(s0,uv,0.).rgb+textureLod(s1,uv,0.).rgb)*g.y; o=vec4(c,1.); }\n";
static const char *FS_AIR = HEAD "in vec2 uv; layout(location=0) out vec4 o; uniform sampler2D a,haz,dep; uniform float k,hazy,f0; uniform vec2 hp; uniform mat4 iVP,VP; uniform vec4 pl,b0,b1,b2; uniform vec3 eye,lo,hi;\n"
"float in_(vec3 p){ vec4 q=vec4(p,1.); vec3 l=vec3(dot(b0,q),dot(b1,q),dot(b2,q)); return all(greaterThan(l,lo))&&all(lessThan(l,hi))?1.:0.; }\n"
"void main(){ vec3 c=texelFetch(a,ivec2(gl_FragCoord.xy),0).rgb*k; if(hazy>.5){ if(f0>0.){ float z=texelFetch(dep,ivec2(gl_FragCoord.xy),0).r; vec4 p=iVP*vec4(uv*2.-1.,z*2.-1.,1.); vec3 w=p.xyz/p.w, d=normalize(w-eye); if(z<1.&&abs(dot(pl,vec4(w,1.)))<.004*distance(w,eye)+.002){ vec3 r=reflect(d,pl.xyz); vec4 q=VP*vec4(w+r*12.,1.); if(q.w>0.){ vec2 u=clamp(q.xy/q.w*.5+.5,vec2(.002),vec2(.998)); float n=1.-abs(dot(d,pl.xyz)), g=0.; for(int i=0;i<3;i++) g+=in_(w+r*(float(i)+.5)*2.4); c+=g/3.*textureLod(haz,u-hp,0.).rgb*(f0+(1.-f0)*n*n*n*n*n); } } }\n"
"  vec4 h=textureLod(haz,uv-hp,0.); c=c*h.a+h.rgb; } o=vec4(c,1.); }\n";
static const char *FS_BRIGHT = HEAD "in vec2 uv; layout(location=0) out vec4 o; uniform sampler2D a; uniform vec2 px; uniform float k; uniform vec4 th; /* threshold, clamp */\n"
"vec3 s(vec2 d){ vec3 c=min(textureLod(a,uv+d*px,0.).rgb*k,vec3(60.)); float m=max(c.r,max(c.g,c.b)); return c*max(m-th.x,0.)/max(m,1e-4); }\n"
"void main(){ o=vec4((s(vec2(-.5,-.5))+s(vec2(.5,-.5))+s(vec2(-.5,.5))+s(vec2(.5,.5)))*.25,1.); }\n";
static const char *FS_DOWN = HEAD "in vec2 uv; layout(location=0) out vec4 o; uniform sampler2D a; uniform vec2 px; void main(){ vec3 c=textureLod(a,uv,0.).rgb*4.; c+=textureLod(a,uv+px*vec2(-1.,-1.),0.).rgb+textureLod(a,uv+px*vec2(1.,-1.),0.).rgb+textureLod(a,uv+px*vec2(-1.,1.),0.).rgb+textureLod(a,uv+px*vec2(1.,1.),0.).rgb; o=vec4(c/8.,1.); }\n";
static const char *FS_UP = HEAD "in vec2 uv; layout(location=0) out vec4 o; uniform sampler2D a,b; uniform vec2 px; uniform float w; void main(){ vec3 c=(textureLod(a,uv+px*vec2(-1.,0.),0.).rgb+textureLod(a,uv+px*vec2(1.,0.),0.).rgb+textureLod(a,uv+px*vec2(0.,-1.),0.).rgb+textureLod(a,uv+px*vec2(0.,1.),0.).rgb)/6.;\n"
" c+=(textureLod(a,uv+px*vec2(-.5,-.5),0.).rgb+textureLod(a,uv+px*vec2(.5,.5),0.).rgb+textureLod(a,uv+px*vec2(-.5,.5),0.).rgb+textureLod(a,uv+px*vec2(.5,-.5),0.).rgb)/12.; o=vec4(mix(textureLod(b,uv,0.).rgb,c,w),1.); }\n";
static const char *FS_STREAK = HEAD "in vec2 uv; layout(location=0) out vec4 o; uniform sampler2D a; uniform vec2 dir; uniform vec4 w; void main(){ o=vec4((textureLod(a,uv,0.).rgb*w.x+textureLod(a,uv+dir,0.).rgb*w.y+textureLod(a,uv+dir*2.,0.).rgb*w.z+textureLod(a,uv+dir*3.,0.).rgb*w.w)/(w.x+w.y+w.z+w.w),1.); }\n";
static const char *FS_FINAL = HEAD
"in vec2 uv; layout(location=0) out vec4 o; uniform sampler2D a; uniform highp sampler3D look; uniform float expo,gam; uniform vec2 lens; uniform int view; uniform float seed; uniform vec2 film; uniform sampler2D hal;\n"
"float sc(float d,float r2){ return 1./(1.+sqrt(max(1.-d*r2,0.))); }\n"
"vec3 pre(vec2 u){ return textureLod(a,u,0.).rgb; }\n"
"vec3 agx(vec3 c){ const mat3 a=mat3(.6274,.0691,.0164,.3293,.9195,.0880,.0433,.0113,.8956), b=mat3(1.6605,-.1246,-.0182,-.5876,1.1329,-.1006,-.0728,-.0083,1.1187);\n"
" const mat3 m=mat3(.856627153315983,.137318972929847,.11189821299995,.0951212405381588,.761241990602591,.0767994186031903,.0482516061458583,.101439036467562,.811302368396859);\n"
" const mat3 n=mat3(1.1271005818144368,-.1413297634984383,-.14132976349843826,-.11060664309660323,1.157823702216272,-.11060664309660294,-.016493938717834573,-.016493938717834257,1.2519364065950405);\n"
" c=m*(a*c); c=clamp((log2(max(c,1e-10))+12.47393)/(4.026069+12.47393),0.,1.); vec3 x2=c*c,x4=x2*x2; c=15.5*x4*x2-40.14*x4*c+31.96*x4-6.868*x2*c+.4298*x2+.1191*c-.00232;\n"
" c=clamp(b*pow(max(n*c,vec3(0.)),vec3(2.2)),0.,1.); return mix(c*12.92,1.055*pow(c,vec3(1./2.4))-.055,step(.0031308,c)); }\n"
"float h(vec2 p){ vec3 q=fract(vec3(p.xyx)*.1031); q+=dot(q,q.yzx+33.33); return fract((q.x+q.y)*q.z); }\n"
"void main(){ vec3 c; if(lens.x!=0.||lens.y>0.){ vec2 p=uv*2.-1.; float r2=dot(p,p), d=clamp(lens.x,-.999,1.), q=clamp(lens.y,0.,1.)*.25; vec3 ds=vec3(clamp(d+q,-.999,1.),d,clamp(d-q,-.999,1.)); c=vec3(0.);\n"
"  vec2 ur=p*sc(ds.r,r2)+.5, ug=p*sc(ds.g,r2)+.5, ub=p*sc(ds.b,r2)+.5; if(abs(q)*r2<.02) c=vec3(pre(ur).r,pre(ug).g,pre(ub).b); else for(int i=0;i<3;i++){ float t=(float(i)+.5)/3.; vec3 x=pre(mix(ur,ug,t)), y=pre(mix(ug,ub,t)); c.r+=x.r*(1.-t)*2./3.; c.g+=(x.g*t+y.g*(1.-t))/3.; c.b+=y.b*t*2./3.; } } else c=pre(uv);\n"
" c*=expo; if(view==3) c=textureLod(look,clamp((log2(max(c,1e-10))+12.47393)/16.5,0.,1.)*(47./48.)+.5/48.,0.).rgb; else if(view==1) c=agx(c); else if(view==0) c=mix(c*12.92,1.055*pow(max(c,vec3(0.)),vec3(1./2.4))-.055,step(.0031308,c)); c=clamp(c,0.,1.); if(gam!=1.) c=pow(c,vec3(1./gam));\n"
" if(film.x>0.){ vec3 q=clamp((c-.7)/.3,0.,1.); vec3 hh=textureLod(hal,uv,0.).rgb*vec3(1.,.7,.5); c=mix(c,1.-(1.-c)*(1.-hh),film.x); }\n"
" float nz=h(gl_FragCoord.xy+seed*17.31)+h(gl_FragCoord.yx+seed*7.77+91.)-1.; c+=nz*(film.y+1.)/255.; o=vec4(c,1.); }\n";
static const char *FS_HAL = HEAD "in vec2 uv; layout(location=0) out vec4 o; uniform sampler2D a; uniform vec2 px; void main(){ vec3 c=(textureLod(a,uv+px*vec2(-1.,-1.),0.).rgb+textureLod(a,uv+px*vec2(1.,-1.),0.).rgb+textureLod(a,uv+px*vec2(-1.,1.),0.).rgb+textureLod(a,uv+px*vec2(1.,1.),0.).rgb)*.25; o=vec4(clamp((c-.7)/.3,0.,1.),1.); }\n";
/* RGB to the video's own layout (NV12, BT.709), four values in each written pixel, so that little has to be copied back */
static const char *FS_Y = HEAD "layout(location=0) out vec4 o; uniform sampler2D a; uniform int hh; float y(ivec2 p){ return dot(texelFetch(a,p,0).rgb,vec3(.182586,.614231,.062007))+16./255.; } void main(){ ivec2 q=ivec2(gl_FragCoord.xy); int x=q.x*4, v=hh-1-q.y; o=vec4(y(ivec2(x,v)),y(ivec2(x+1,v)),y(ivec2(x+2,v)),y(ivec2(x+3,v))); }\n";
static const char *FS_UV = HEAD "layout(location=0) out vec4 o; uniform sampler2D a; uniform int hh; vec2 u(ivec2 p){ vec3 c=(texelFetch(a,p,0).rgb+texelFetch(a,p+ivec2(1,0),0).rgb+texelFetch(a,p+ivec2(0,-1),0).rgb+texelFetch(a,p+ivec2(1,-1),0).rgb)*.25; return vec2(dot(c,vec3(-.100644,-.338572,.439216)),dot(c,vec3(.439216,-.398942,-.040274)))+128./255.; } void main(){ ivec2 q=ivec2(gl_FragCoord.xy); int x=q.x*4, v=hh-1-q.y*2; o=vec4(u(ivec2(x,v)),u(ivec2(x+2,v))); }\n";
