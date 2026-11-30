"""물속: 실패 물고기 잘 보이게(주황 테두리 + 붉은 빛 + 덜 눕힘) · 처리 창 오른쪽 위 '↻ 전체 다시 시도'."""
import sys

base = "web/pond/"


def sub(p, pairs):
    s = open(base + p, encoding='utf-8').read()
    for a, b in pairs:
        if a not in s:
            sys.exit(f"없음: {p}: {a[:70]!r}")
        s = s.replace(a, b, 1)
    open(base + p, 'w', encoding='utf-8').write(s)


sub('pond-underwater.html', [
    # 테두리: 도트 한 칸 두께로 실루엣을 8방향에 깔고 그 위에 원래 물고기
    ("function buildPend(p){", """function outlined(c,col){const s=document.createElement('canvas');s.width=c.width;s.height=c.height;const sg=s.getContext('2d');
  sg.drawImage(c,0,0);sg.globalCompositeOperation='source-in';sg.fillStyle=col;sg.fillRect(0,0,s.width,s.height);
  const o=document.createElement('canvas');o.width=c.width;o.height=c.height;const g=o.getContext('2d');
  for(const [dx,dy] of [[-1,0],[1,0],[0,-1],[0,1],[-1,-1],[1,1],[-1,1],[1,-1]])g.drawImage(s,dx*CELL,dy*CELL);g.drawImage(c,0,0);return o;}
function buildPend(p){"""),
    ("p.tex=new THREE.CanvasTexture(sh.c);p.tex.colorSpace=THREE.SRGBColorSpace;p.tex.magFilter=THREE.NearestFilter;p.tex.repeat.set(1/FR,1);\n    p.mat=new THREE.MeshBasicMaterial({map:p.tex,transparent:true,alphaTest:.08,side:THREE.DoubleSide});p.mesh=new THREE.Mesh(new THREE.PlaneGeometry(sh.fw*PXW,sh.fh*PXW),p.mat);p.w=sh.fw*PXW;}",
     "p.tex=new THREE.CanvasTexture(outlined(sh.c,'#ff7a3d'));p.tex.colorSpace=THREE.SRGBColorSpace;p.tex.magFilter=THREE.NearestFilter;p.tex.repeat.set(1/FR,1);\n    p.mat=new THREE.MeshBasicMaterial({map:p.tex,transparent:true,alphaTest:.08,side:THREE.DoubleSide});p.mesh=new THREE.Mesh(new THREE.PlaneGeometry(sh.fw*PXW,sh.fh*PXW),p.mat);p.w=sh.fw*PXW;\n"
     "    p.glow=new THREE.Sprite(new THREE.SpriteMaterial({map:glowTex,color:0xff5030,transparent:true,blending:THREE.AdditiveBlending,depthWrite:false,fog:false}));p.glow.scale.set(2.4,1.5,1);scene.add(p.glow);} // 실패: 붉은 빛"),
    ("    if(fail){p.mesh.position.set(x0,FLOOR+gh*.14,z0);p.mesh.rotation.set(-1.05,yawP,.1);",
     "    if(fail){p.mesh.position.set(x0,FLOOR+gh*.2,z0);p.mesh.rotation.set(-.75,yawP,.1);"),
    ("p.tex.offset.x=(k<.45?Math.floor(k*14)%FR:0)/FR;}",
     "p.tex.offset.x=(k<.45?Math.floor(k*14)%FR:0)/FR;\n      if(p.glow){p.glow.position.copy(p.mesh.position);p.glow.position.y+=.12;p.glow.material.opacity=(.55+.3*Math.sin(T*3+p.ph))*p.mat.opacity;}}"),
    # 처리 창: 실패가 있으면 오른쪽 위에 전체 다시 시도
    ("${fl?`<span><b class=\"f\">실패</b> ${fl}</span>`:''}</div><ul>",
     "${fl?`<span><b class=\"f\">실패</b> ${fl}</span><button class=\"rall\" data-retryall title=\"실패한 자료를 모두 다시 시도\">↻ 전체 다시 시도</button>`:''}</div><ul>"),
    ("pendEl.addEventListener('click',e=>{const li=e.target.closest('li');if(!li)return;",
     "pendEl.addEventListener('click',e=>{if(e.target.closest('[data-retryall]')){const L=pend.filter(p=>p.state==='fail');L.forEach(retry);return;}\n  const li=e.target.closest('li');if(!li)return;"),
    (".pend .ph b{font-weight:400;color:var(--amber)}",
     ".pend .ph{align-items:center}.pend .ph .rall{margin-left:auto;background:none;border:2px solid var(--rust);color:#ffb36b;font:inherit;font-size:11px;padding:2px 6px;cursor:pointer}.pend .ph .rall:hover{border-color:var(--amber);color:var(--amber)}\n.pend .ph b{font-weight:400;color:var(--amber)}"),
    # 더 크게 · 더 가깝게 · 머리 위 '!' 표시
    ("const sh=fishSheet({text:p.text,cat:'none',kind:p.kind,days:null,sz:.9,seed:1,fail:true});",
     "const sh=fishSheet({text:p.text,cat:'none',kind:p.kind,days:null,sz:1.35,seed:1,fail:true});"),
    ("p.glow.scale.set(2.4,1.5,1);scene.add(p.glow);} // 실패: 붉은 빛",
     """p.glow.scale.set(3.2,2,1);scene.add(p.glow);
    p.bang=new THREE.Sprite(new THREE.SpriteMaterial({map:bangTex,transparent:true,depthWrite:false,depthTest:false,fog:false}));p.bang.scale.set(.32,.56,1);p.bang.renderOrder=22;scene.add(p.bang);} // 실패: 붉은 빛 + !"""),
    ("function buildPend(p){if(p.mesh){scene.remove(p.mesh);p.mat.dispose();p.tex.dispose();}if(p.glow){scene.remove(p.glow);p.glow.material.dispose();p.glow=null;}",
     "function buildPend(p){if(p.mesh){scene.remove(p.mesh);p.mat.dispose();p.tex.dispose();}if(p.glow){scene.remove(p.glow);p.glow.material.dispose();p.glow=null;}if(p.bang){scene.remove(p.bang);p.bang.material.dispose();p.bang=null;}"),
    ("function removePend(p){", "function removePend(p){if(p.bang){scene.remove(p.bang);p.bang.material.dispose();p.bang=null;}"),
    ("    if(fail){p.mesh.position.set(x0,FLOOR+gh*.2,z0);", "    if(fail){p.mesh.position.set(x0*.7,FLOOR+gh*.2,z0*.7);"),
    ("p.glow.material.opacity=(.55+.3*Math.sin(T*3+p.ph))*p.mat.opacity;}}",
     """p.glow.material.opacity=(.55+.3*Math.sin(T*3+p.ph))*p.mat.opacity;}
      if(p.bang){p.bang.position.copy(p.mesh.position);p.bang.position.y+=.75+Math.abs(Math.sin(T*2.4+p.ph))*.18;p.bang.material.opacity=p.mat.opacity;}}"""),
    ("function outlined(c,col){", """const bangTex=canvasTex(5*6,9*6,g=>{const C=6,Q=(x,y,c)=>{g.fillStyle=c;g.fillRect(x*C,y*C,C,C);};for(let y=0;y<9;y++)for(let x=0;x<5;x++)Q(x,y,'#0e1716');
  for(let y=1;y<6;y++)for(let x=1;x<4;x++)Q(x,y,'#ff7a3d');for(let x=1;x<4;x++){Q(x,7,'#ff7a3d');}Q(2,1,'#ffd9a0');}); // 도트 '!' 표지
function outlined(c,col){"""),
])
print('ok')
