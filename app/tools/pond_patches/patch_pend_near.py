"""물속: 정리 중 알·실패 물고기를 발밑 가까이 모아 띄우고(바닥은 멀어서 안 보임), 테두리가 숨 쉬듯 빛나게."""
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
    # 빛나는 테두리: 실루엣을 바깥으로 넓힌 고리(가운데는 비움) → 덧셈 혼합으로 빛처럼
    ("function outlined(c,col){", """function rimTex(c,col,k){const s=document.createElement('canvas');s.width=c.width;s.height=c.height;const sg=s.getContext('2d');
  sg.drawImage(c,0,0);sg.globalCompositeOperation='source-in';sg.fillStyle=col;sg.fillRect(0,0,s.width,s.height);
  const o=document.createElement('canvas');o.width=c.width;o.height=c.height;const g=o.getContext('2d');
  for(let dx=-k;dx<=k;dx+=2)for(let dy=-k;dy<=k;dy+=2)if(dx||dy)g.drawImage(s,dx,dy);g.globalCompositeOperation='destination-out';g.drawImage(c,0,0);
  const t=new THREE.CanvasTexture(o);t.colorSpace=THREE.SRGBColorSpace;t.magFilter=THREE.NearestFilter;return t;}
function outlined(c,col){"""),
    ("p.mesh=new THREE.Mesh(new THREE.PlaneGeometry(.5,.5),p.mat);p.w=.5;", "p.mesh=new THREE.Mesh(new THREE.PlaneGeometry(.62,.62),p.mat);p.w=.62;"),
    ("  p.mesh.rotation.order='YXZ';p.mesh.userData.p=p;scene.add(p.mesh);renderPend();}",
     """  const rt=rimTex(p.tex.image,p.state==='proc'?'#ffd27a':'#ff6a3d',p.state==='proc'?6:10);rt.repeat.copy(p.tex.repeat);
  p.rim=new THREE.Mesh(p.mesh.geometry,new THREE.MeshBasicMaterial({map:rt,transparent:true,blending:THREE.AdditiveBlending,depthWrite:false,side:THREE.DoubleSide,fog:false}));p.mesh.add(p.rim);
  p.mesh.rotation.order='YXZ';p.mesh.userData.p=p;scene.add(p.mesh);renderPend();}"""),
    ("function buildPend(p){if(p.mesh){scene.remove(p.mesh);", "function buildPend(p){if(p.rim){p.rim.material.map.dispose();p.rim.material.dispose();p.rim=null;}if(p.mesh){scene.remove(p.mesh);"),
    ("function removePend(p){", "function removePend(p){if(p.rim){p.rim.material.map.dispose();p.rim.material.dispose();p.rim=null;}"),
    # 자리: 바닥(12칸 앞) 대신 발밑 가까이 떠 있게. 알은 둥둥, 실패는 배를 뒤집고 둥둥
    ("    if(fail){p.mesh.position.set(x0*.7,FLOOR+gh*.2,z0*.7);p.mesh.rotation.set(-.75,yawP,.1);",
     "    const NR=6.2+(p.ph>3?.8:0),tN=-Math.PI/2-.1+(p.th+Math.PI/2)*.7,xN=Math.cos(tN)*NR,zN=Math.sin(tN)*NR; // 발밑 가까이(오른쪽 어항 받침 돌은 피함)\n"
     "    if(fail){p.mesh.position.set(xN,CAMY-2.8+Math.sin(T*.9+p.ph)*.05,zN);p.mesh.rotation.set(0,yawP,Math.PI+Math.sin(T*.7+p.ph)*.12); // 배를 뒤집고 떠 있음"),
    ("    else{p.mesh.position.set(x0,FLOOR+gh*.5+Math.sin(T*1.3+p.ph)*.015,z0);",
     "    else{p.mesh.position.set(xN,CAMY-3.1+Math.sin(T*1.3+p.ph)*.06,zN);"),
    ("    p.vis=p.gone?Math.max(0,p.vis-dt*6):1;",
     "    if(p.rim){p.rim.material.map.offset.x=p.tex.offset.x;p.rim.material.opacity=(.5+.5*Math.sin(T*3.2+p.ph))*p.mat.opacity;} // 테두리가 숨 쉬듯\n    p.vis=p.gone?Math.max(0,p.vis-dt*6):1;"),
    ("pitchT=clamp(Math.atan2(FLOOR-CAMY,Math.hypot(x,z)),-.6,.6);}", "pitchT=-.12;}"),
])
print('ok')
