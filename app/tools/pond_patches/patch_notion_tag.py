"""📒 노션에서 가져온 자료 물고기: 꼬리 끝에 끈으로 매단 작은 네모 꼬리표('N' 마크). 물속·줌아웃 둘 다.
물속은 물고기 그림이 헤엄 방향에 따라 좌우로 뒤집히므로, 꼬리표는 그림에 그리지 않고 늘 카메라를 보는 작은 판(스프라이트)으로 꼬리 끝에 매단다."""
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
    # 끈 자리만큼 그림을 넓히고, 꼬리 끝 위치를 알려 줌
    ("fw=len+CELL*3,rows=", "fw=len+CELL*(f.notion?6:3),rows="),
    ("  if(f.priv){ // 개인정보가 든 자료: 눈에 선글라스", """  if(f.notion){ // 노션 자료: 꼬리 끝에 끈(꼬리표는 따로 매단 판)
    for(let fr=0;fr<FR;fr++){const ph=fr/FR*Math.PI*2,ox=fr*fw+CELL,tx=ox+cols*CELL,ty=cy+Math.sin(ph-4)*Hh*.2;g.globalAlpha=1;g.fillStyle='#cfcac0';
      g.fillRect(tx+CELL,ty-CELL/2,CELL*2,CELL);}}
  if(f.priv){ // 개인정보가 든 자료: 눈에 선글라스"""),
    ("  return {c,fw,fh};", "  return {c,fw,fh,tailX:CELL+cols*CELL};"),
    ("if(R){f.r=R;f.id=R.id;", "if(R){f.r=R;f.id=R.id;f.notion=R.item.source==='노션';"),
    ("function setTex(f){const sh=fishSheet(f);f.tex.image=sh.c;f.tex.needsUpdate=true;}",
     """const tagTex=canvasTex(48,48,g=>{const C=6,Q=(i,j,c)=>{g.fillStyle=c;g.fillRect(i*C,j*C,C,C);};   // 노션 꼬리표: 테두리 + 흰 여백 + N
  for(let i=0;i<8;i++)for(let j=0;j<8;j++)Q(i,j,(i===0||i===7||j===0||j===7)?'#151515':'#f4f1ea');
  for(const j of [2,3,4,5]){Q(2,j,'#151515');Q(5,j,'#151515');}Q(3,3,'#151515');Q(4,4,'#151515');}),tagV=new THREE.Vector3();
const tagX=sh=>(sh.tailX+CELL*5.5-sh.fw/2)*PXW;
function setTex(f){const sh=fishSheet(f);f.tex.image=sh.c;f.tex.needsUpdate=true;if(f.tag)f.tagX=tagX(sh);}"""),
    ("mesh.userData.f=f;scene.add(mesh);",
     "mesh.userData.f=f;scene.add(mesh);\n  if(f.notion){f.tagX=tagX(sh);f.tag=new THREE.Sprite(new THREE.SpriteMaterial({map:tagTex,transparent:true,depthWrite:false}));scene.add(f.tag);}"),
    ("f.mesh.scale.set(f.flip*bs*kb,bs*kb,1);}",
     "f.mesh.scale.set(f.flip*bs*kb,bs*kb,1);\n      if(f.tag){f.mesh.updateMatrixWorld();tagV.set(f.tagX,0,0);f.mesh.localToWorld(tagV);f.tag.position.copy(tagV);const ts=.32*bs*kb;f.tag.scale.set(ts,ts,1);f.tag.material.opacity=f.mat.opacity;f.tag.renderOrder=f.mesh.renderOrder;}}"),
    ("function removeFish(f){for(const m of [f.mesh,f.shadow,f.halo])", "function removeFish(f){for(const m of [f.mesh,f.shadow,f.halo,f.tag])"),
])

sub('pond-dot.html', [
    ("      cb(gx,gy,col,ch,fr,band);\n    }}\n}",
     """      cb(gx,gy,col,ch,fr,band);
    }}
  if(f.r&&f.r.item&&f.r.item.source==='노션'){ // 노션에서 가져온 자료: 꼬리 끝에 끈 + 네모 꼬리표(N)
    const a=sp[SEG],b=sp[SEG-1],dl=Math.hypot(a.x-b.x,a.y-b.y)||1,dx=(a.x-b.x)/dl,dy=(a.y-b.y)/dl;
    const put=(x,y,col,ch)=>{const gx=Math.floor(x/CELL),gy=Math.floor(y/CELL);if(gx>=0&&gy>=0&&gx<COLS&&gy<ROWS)cb(gx,gy,col,ch,1,1);};
    put(a.x+dx*CELL*1.2,a.y+dy*CELL*1.2,1,'-');
    const cx=a.x+dx*CELL*3.2,cy=a.y+dy*CELL*3.2;
    for(let i=-1;i<=1;i++)for(let j=-1;j<=1;j++)put(cx+i*CELL,cy+j*CELL,i||j?0:3,i||j?'#':'N');}
}"""),
])
print('ok')
