import base64, json
from functools import lru_cache
from pathlib import Path
from urllib.request import urlopen
import pandas as pd
from demoparser2 import DemoParser
import radar

URL_ICONES = "https://raw.githubusercontent.com/zenojunior/cs2d/main/apps/app/public/weapons/{}.svg"
ICONES = ("ak47 aug awp bizon c4 cz75 deagle decoy defuse duals famas fiveseven flash g3sg1 galil glock he headshot hkp2000 "
          "incendiary knife m4a1s m4a4 mac10 mag7 molotov mp5 mp7 mp9 negev nova p250 p90 para sawedoff scar scout "
          "sg556 smoke taser tec9 ump45 usp-s vest vesthelm xm1014").split()


@lru_cache(maxsize=1)
def icones():
    """Baixa as silhuetas na primeira vez; sem internet, o replay mostra os nomes."""
    pasta = Path(__file__).with_name("icones")
    pasta.mkdir(exist_ok=True)
    saida = {}
    for n in ICONES:
        arq = pasta / f"{n}.svg"
        try:
            if not arq.exists():
                with urlopen(URL_ICONES.format(n), timeout=10) as r:
                    arq.write_bytes(r.read())
            saida[n] = "data:image/svg+xml;base64," + base64.b64encode(arq.read_bytes()).decode()
        except Exception:
            pass
    return saida


PASSO = 16  # 4 amostras por segundo
EFEITOS = {"smokegrenade_detonate": ("smoke", 18), "inferno_startburn": ("fogo", 7),
           "flashbang_detonate": ("flash", 0.5), "hegrenade_detonate": ("he", 0.5)}


def num(v):
    return 0 if v is None or pd.isna(v) else v


def lista(v):
    return [str(i) for i in v] if hasattr(v, "__iter__") and not isinstance(v, str) else []


PROJETEIS = {"CSmokeGrenadeProjectile": "smoke", "CFlashbangProjectile": "flash",
             "CHEGrenadeProjectile": "he", "CMolotovProjectile": "fogo", "CDecoyProjectile": "decoy"}


def granadas(caminho):
    """Posições em voo de todas as granadas da demo."""
    g = DemoParser(caminho).parse_grenades()
    if not isinstance(g, pd.DataFrame) or g.empty:
        return pd.DataFrame(columns=["grenade_type", "grenade_entity_id", "x", "y", "z", "tick", "name"])
    g = g[g["grenade_type"].isin(list(PROJETEIS)) & g["x"].notna()]
    return g[["grenade_type", "grenade_entity_id", "x", "y", "z", "tick", "name"]]


def trajetos(g, inicio, fim):
    """[tipo, quem, [[segundo, x, y], ...]] de cada granada lançada no round."""
    g = g[g["tick"].between(inicio, fim)].sort_values(["grenade_entity_id", "tick"])
    if g.empty:
        return []
    # o mesmo id é reaproveitado: um intervalo sem dados indica outra granada
    novo = (g["grenade_entity_id"].diff() != 0) | (g["tick"].diff() > 8)
    saida = []
    for _, t in g.groupby(novo.cumsum()):
        pontos = list(zip(t["tick"].tolist(), t["x"].tolist(), t["y"].tolist()))
        # corta o tempo em que ela já está parada no chão (a smoke continua existindo)
        ultimo = len(pontos) - 1
        while ultimo and abs(pontos[ultimo - 1][1] - pontos[-1][1]) + abs(pontos[ultimo - 1][2] - pontos[-1][2]) < 2:
            ultimo -= 1
        caminho = pontos[:ultimo:4] + [pontos[ultimo]]
        saida.append([PROJETEIS[t["grenade_type"].iloc[0]], str(t["name"].iloc[0]),
                      [[round((tk - inicio) / 64, 2), round(x), round(y)] for tk, x, y in caminho]])
    return saida


def dados(caminho, inicio, proximo):
    p = DemoParser(caminho)
    fim = proximo or inicio + 64 * 175
    fins = p.parse_event("round_end")
    if isinstance(fins, pd.DataFrame) and not fins.empty:
        depois = [t for t in fins["tick"] if inicio + 192 < t <= fim]
        if depois:
            fim = min(depois)
    ticks = list(range(int(inicio), int(fim) + 1, PASSO))
    df = p.parse_ticks(["X", "Y", "Z", "yaw", "team_num", "is_alive", "health", "armor_value",
                        "has_helmet", "has_defuser", "balance", "active_weapon_name", "inventory"], ticks=ticks)
    quadros = {t: [] for t in ticks}
    for l in df.to_dict("records"):
        if l["tick"] in quadros and l["is_alive"] and pd.notna(l["X"]):
            quadros[l["tick"]].append([str(l["steamid"]), str(l["name"]), float(l["X"]), float(l["Y"]),
                                       float(l["Z"]), float(l["yaw"]), int(l["team_num"]), int(l["health"]), int(num(l.get("armor_value"))),
                                       bool(num(l.get("has_helmet"))), bool(num(l.get("has_defuser"))),
                                       int(num(l.get("balance"))), str(l.get("active_weapon_name") or ""),
                                       lista(l.get("inventory"))])
    efeitos = []
    for nome, (tipo, dura) in EFEITOS.items():
        e = p.parse_event(nome)
        if isinstance(e, pd.DataFrame) and not e.empty:
            efeitos += [[tipo, (l["tick"] - inicio) / 64, dura, float(l["x"]), float(l["y"]),
                        str(l.get("user_name") or "?")]
                        for l in e.to_dict("records") if inicio <= l["tick"] <= fim]
    disparos = []
    w = p.parse_event("weapon_fire")
    if isinstance(w, pd.DataFrame) and not w.empty:
        w = w[w["tick"].between(inicio, fim)
              & ~w["weapon"].astype(str).str.contains("grenade|flashbang|molotov|decoy|knife|bayonet|c4")]
        disparos = [[(l["tick"] - inicio) / 64, str(l["user_steamid"])] for l in w.to_dict("records")]
    return [quadros[t] for t in ticks], efeitos, fim, disparos


def html(mapa, eu, quadros, efeitos, mortes, disparos=(), base_kda=None, voos=(), comecar=0):
    radar.imagem(mapa)  # baixa se faltar
    img = base64.b64encode((radar.PASTA / f"{mapa}.png").read_bytes()).decode()
    px, py, esc = radar.MAPAS[mapa]
    d = json.dumps({"q": quadros, "e": efeitos, "k": mortes, "eu": str(eu), "px": px, "py": py,
                    "s": esc, "baixo": radar.NIVEIS.get(mapa), "t0": comecar, "ic": icones(), "tiros": list(disparos), "base": base_kda or {}, "voos": list(voos)}).replace("</", "<\\/")
    return MODELO.replace("__IMG__", img).replace("__D__", d)


MODELO = """<style>body{margin:0;background:#141318;color:#e5e7eb;font:12px sans-serif}
.barra{display:flex;gap:8px;align-items:center;margin-top:8px;background:#1e1c24;border-radius:10px;padding:6px}
#rel{font-size:22px;min-width:64px;text-align:center}.linha{flex:1;position:relative}.linha input{width:100%;accent-color:#ff7a45;margin:0}
#marcas{position:absolute;inset:-7px 7px;pointer-events:none}#marcas i{position:absolute;width:2px;height:100%}
.time{display:flex;justify-content:space-between;font-weight:700;text-transform:uppercase;letter-spacing:1px;margin:6px 2px 2px}button,select{background:#1e1c24;color:#fff;border:1px solid #2e2b37;border-radius:8px;padding:6px 12px}
html,body{height:100%;overflow:hidden}body{display:flex;flex-direction:column}
.g{flex:1;min-height:0;display:grid;grid-template-columns:270px minmax(0,1fr) 200px;grid-template-rows:100%;gap:10px}
.col{overflow-y:auto;scrollbar-width:none;line-height:1.55}.meio{position:relative;min-height:0;min-width:0;overflow:hidden}.meio canvas{position:absolute;inset:0}
#c{width:100%;height:100%;cursor:grab}@media(max-width:1000px){.g{grid-template-columns:200px minmax(0,1fr) 150px}}@media(max-width:700px){.g{grid-template-columns:160px minmax(0,1fr) 110px}}
.p{background:#1e1c24;border-radius:8px;overflow:hidden;margin-bottom:5px}.p .l{padding:1px 8px}.topo{color:#111;font-weight:700}.kda{color:#cbd5e1}.dados{align-items:center;gap:4px;min-height:22px}.inv{flex:1;overflow:hidden;white-space:nowrap}.inv img{max-width:28px!important}.inv .u{padding:0 3px;margin:0 2px 0 0}.m{opacity:.35}
.l{display:flex;justify-content:space-between}.u{display:inline-block;padding:1px 6px;margin:2px 2px 0 0;border-radius:6px;background:#2e2b37;font-size:11px}</style>
<div class="g"><div class="col"><div id="tr"></div><div id="ct"></div></div>
<div class="meio"><canvas id="c" width="1024" height="1024"></canvas></div>
<div class="col"><div id="k"></div><div id="ut"></div></div></div>
<div class="barra"><b id="rel"></b><button id="b">▶</button><select id="v"><option value="1">1x</option><option value="2">2x</option><option value="4">4x</option></select>
<div class="linha"><div id="marcas"></div><input id="r" type="range" min="0" step="0.05" value="0"></div> <label><input id="tj" type="checkbox" checked> Trajetos</label> Nomes <input id="tn" type="range" min="0.4" max="1.3" step="0.05" value="0.7" style="width:90px"></div>
<script>
const D=__D__,el=id=>document.getElementById(id),c=el('c').getContext('2d'),r=el('r'),b=el('b'),img=new Image();
const X=x=>(x-D.px)/D.s,Y=y=>(D.py-y)/D.s,passo=0.25;let on=false,antes=0,T=0;
r.max=(D.q.length-1)*passo;
const esc=s=>String(s).replace(/[&<>"]/g,x=>'&#'+x.charCodeAt(0)+';');
const NOMES={smoke:'💨 Smoke',fogo:'🔥 Molotov',flash:'⚡ Flash',he:'💣 HE'};
const G=[[/smoke/i,'💨 Smoke'],[/flash/i,'⚡ Flash'],[/explosive|hegrenade/i,'💣 HE'],[/molotov|incendiary/i,'🔥 Molotov'],[/decoy/i,'Decoy'],[/c4/i,'🧨 C4']];
const granada=n=>(G.find(g=>g[0].test(n))||[])[1];
const todos={};for(const q of D.q)for(const p of q)if(!todos[p[0]])todos[p[0]]=p;
const ARQ={'AK-47':'ak47','M4A4':'m4a4','M4A1-S':'m4a1s','AWP':'awp','Desert Eagle':'deagle','Glock-18':'glock','USP-S':'usp-s','P2000':'hkp2000','P250':'p250','Five-SeveN':'fiveseven','Tec-9':'tec9','CZ75-Auto':'cz75','Dual Berettas':'duals','Galil AR':'galil','FAMAS':'famas','SG 553':'sg556','AUG':'aug','SSG 08':'scout','SCAR-20':'scar','G3SG1':'g3sg1','MAC-10':'mac10','MP9':'mp9','MP7':'mp7','MP5-SD':'mp5','UMP-45':'ump45','P90':'p90','PP-Bizon':'bizon','Nova':'nova','XM1014':'xm1014','Sawed-Off':'sawedoff','MAG-7':'mag7','M249':'para','Negev':'negev','Zeus x27':'taser','Smoke Grenade':'smoke','Flashbang':'flash','High Explosive Grenade':'he','Molotov':'molotov','Incendiary Grenade':'incendiary','Decoy Grenade':'decoy','C4 Explosive':'c4'};
const chave=n=>ARQ[n]||(/knife|bayonet|karambit|daggers/i.test(n)?'knife':null);
const IM={};for(const k in D.ic){const im=new Image();im.onload=()=>{if(!im.width)return;const o=document.createElement('canvas');
o.height=40;o.width=Math.round(40*im.width/im.height);const g=o.getContext('2d');g.drawImage(im,0,0,o.width,o.height);
g.globalCompositeOperation='source-in';g.fillStyle='#fff';g.fillRect(0,0,o.width,o.height);IM[k]=o};im.src=D.ic[k]}
const icone=(n,ativo)=>{const k=chave(n);return `<span class="u" title="${esc(n)}" style="${ativo?'background:#ff7a45;color:#000':''}">${D.ic[k]?`<img src="${D.ic[k]}" style="height:13px;max-width:42px;vertical-align:middle;filter:brightness(0)${ativo?'':' invert(1)'}">`:esc(n)}</span>`};

try{if(localStorage.nomes)el('tn').value=localStorage.nomes}catch(e){}
el('tn').oninput=()=>{try{localStorage.nomes=el('tn').value}catch(e){}desenha()};
let box=[0,0,1024,1024],Z=1,cx=512,cy=512,K=1,arrasto=null;
function recorta(){try{const o=document.createElement('canvas');o.width=o.height=256;const g=o.getContext('2d');g.drawImage(img,0,0,256,256);
const d=g.getImageData(0,0,256,256).data;let a=256,z=0,e=256,f=0;
for(let y=0;y<256;y++)for(let x=0;x<256;x++)if(d[(y*256+x)*4+3]>20){a=Math.min(a,x);z=Math.max(z,x);e=Math.min(e,y);f=Math.max(f,y)}
if(z>a)box=[a*4-12,e*4-12,(z-a)*4+28,(f-e)*4+28]}catch(err){}centraliza()}
function centraliza(){Z=1;cx=box[0]+box[2]/2;cy=box[1]+box[3]/2}
function enquadra(){const v=el('c'),w=v.clientWidth||1024,h=v.clientHeight||1024;if(v.width!=w)v.width=w;if(v.height!=h)v.height=h;
K=Math.min(w/box[2],h/box[3])*Z;c.setTransform(1,0,0,1,0,0);c.clearRect(0,0,w,h);c.setTransform(K,0,0,K,w/2-cx*K,h/2-cy*K)}
el('c').onwheel=e=>{e.preventDefault();Z=Math.max(1,Math.min(6,Z*(e.deltaY<0?1.2:1/1.2)));if(Z==1)centraliza();desenha()};
el('c').onmousedown=e=>arrasto=[e.clientX,e.clientY];onmouseup=()=>arrasto=null;
el('c').onmousemove=e=>{if(!arrasto)return;cx-=(e.clientX-arrasto[0])/K;cy-=(e.clientY-arrasto[1])/K;arrasto=[e.clientX,e.clientY];desenha()};
el('tj').onchange=()=>desenha();
el('c').ondblclick=()=>{centraliza();desenha()};onresize=()=>desenha();
const E=()=>+el('tn').value/Math.sqrt(Z);
function circ(x,y,raio,cor){c.fillStyle=cor;c.beginPath();c.arc(x,y,raio,0,7);c.fill()}
function texto(s,x,y){c.font=`bold ${18*E()}px sans-serif`;c.textAlign='center';c.lineWidth=4*E();c.strokeStyle='#000';c.strokeText(s,x,y);c.fillStyle='#fff';c.fillText(s,x,y)}
function cartao(p,vivo){const [sid,nome,,,,,time,hp,col,cap,kit,din,arma,inv]=p;
const armas=inv.filter(n=>chave(n)!='knife');
if(chave(arma)=='knife')armas.push(arma);
const prot=cap?'vesthelm':col>0?'vest':null;
const cor=time==3?'#6f8fd0':'#e3a23c';
const feitos=D.k.filter(k=>k[0]<=T);
const [bk,ba,bd]=D.base[sid]||[0,0,0];
const kda=[bk+feitos.filter(k=>k[5]==sid).length,ba+feitos.filter(k=>k[7]==sid).length,bd+feitos.filter(k=>k[6]==sid).length];
return `<div class="p ${vivo?'':'m'}"><div class="l topo" style="background:linear-gradient(90deg,${cor} ${vivo?hp:0}%,${cor}55 ${vivo?hp:0}%)"><span>${vivo?hp:'☠'} &nbsp;${sid==D.eu?'⭐ ':''}${esc(nome)}</span><span>${[vivo&&prot,vivo&&kit&&'defuse'].filter(k=>D.ic[k]).map(k=>`<img src="${D.ic[k]}" title="${k}" style="height:13px;margin-left:5px;filter:brightness(0)">`).join('')}</span></div>
<div class="l dados"><span style="color:#4ade80">$${din}</span><span class="inv">${vivo?armas.map(n=>icone(n,n==arma)).join(''):''}</span><span class="kda">${kda.join(' / ')}</span></div></div>`}
function põe(id,h){const e=el(id);if(e.h!==h){e.h=h;e.innerHTML=h}}
function desenha(){const t=T,i=Math.floor(t/passo),a=t/passo-i,q=D.q[i]||[];enquadra();c.drawImage(img,0,0,1024,1024);
for(const [tipo,ini,dura,x,y,quem] of D.e){if(t<ini||t>ini+Math.max(dura,1.5))continue;
circ(X(x),Y(y),(tipo=='flash'?60:tipo=='he'?80:144)/D.s,{smoke:'#cfd3dcbb',fogo:'#ff6a0099',flash:'#ffffff99',he:'#ff222288'}[tipo]);texto(NOMES[tipo]+' · '+quem,X(x),Y(y))}
if(el('tj').checked)for(const [tipo,quem,pts] of D.voos){const ini=pts[0][0],chegou=pts[pts.length-1][0];
if(t<ini||t>chegou+2)continue;
const cor={smoke:'#e5e7eb',flash:'#fff200',he:'#ff4444',fogo:'#ff8a1f',decoy:'#4ade80'}[tipo];
let j=0;while(j<pts.length-1&&pts[j+1][0]<=t)j++;
let [,x,y]=pts[j];const prox=pts[j+1];if(prox){const f=(t-pts[j][0])/(prox[0]-pts[j][0]||1);x+=(prox[1]-x)*f;y+=(prox[2]-y)*f}
c.globalAlpha=t>chegou?Math.max(0,1-(t-chegou)/2):1;c.strokeStyle=cor;c.lineWidth=3;c.setLineDash([10,6]);c.beginPath();
c.moveTo(X(pts[0][1]),Y(pts[0][2]));for(let k=1;k<=j;k++)c.lineTo(X(pts[k][1]),Y(pts[k][2]));c.lineTo(X(x),Y(y));c.stroke();c.setLineDash([]);
circ(X(pts[0][1]),Y(pts[0][2]),4,cor);circ(X(x),Y(y),9,'#000');circ(X(x),Y(y),6,cor);
if(t<=chegou)texto(quem,X(x),Y(y)-14*E());c.globalAlpha=1}
for(const p of q){const n=(D.q[i+1]||[]).find(o=>o[0]==p[0])||p;
const x=X(p[2]+(n[2]-p[2])*a),y=Y(p[3]+(n[3]-p[3])*a),g=p[5]*Math.PI/180,cor=p[6]==3?'#4da3ff':'#ffb13d';
c.strokeStyle=cor;c.lineWidth=4;c.beginPath();c.moveTo(x,y);c.lineTo(x+28*Math.cos(g),y-28*Math.sin(g));c.stroke();
const atira=D.tiros.some(s=>s[1]==p[0]&&t>=s[0]&&t-s[0]<0.15);
if(atira){c.strokeStyle='#fff200';c.lineWidth=3;c.beginPath();c.moveTo(x,y);c.lineTo(x+90*Math.cos(g),y-90*Math.sin(g));c.stroke();circ(x,y,24*Math.max(E(),.7),'#fff200cc')}
circ(x,y,(p[0]==D.eu?16:12)*Math.max(E(),.7),p[0]==D.eu?'#fff':'#000');circ(x,y,10*Math.max(E(),.7),D.baixo!==null&&p[4]<D.baixo?'#555':cor);
const im=IM[chave(p[12])];if(im){const h=18*E(),w=Math.min(64*E(),h*im.width/im.height);
c.drawImage(im,x-w/2,y-34*E(),w,h);texto(p[1],x,y-40*E())}else{texto(p[1],x,y-32*E());texto(p[12],x,y-14*E())}}
for(const [id,time,rot,cr] of [['tr',2,'Terroristas','#e3a23c'],['ct',3,'Contraterroristas','#6f8fd0']]){const h=`<div class="time" style="color:${cr}"><span>${rot}</span><span>${q.filter(p=>p[6]==time).length}</span></div>`+Object.values(todos).filter(p=>p[6]==time).map(p=>{const v=q.find(o=>o[0]==p[0]);return cartao(v||p,!!v)}).join('');
if(el(id).h!==h){el(id).h=h;el(id).innerHTML=h}}
põe('k','<b>Kills</b>'+D.k.filter(k=>k[0]<=t).map(k=>`<div>${k[0].toFixed(0)}s · <b>${esc(k[1])}</b> ${D.ic[k[2]]?`<img src="${D.ic[k[2]]}" title="${esc(k[2])}" style="height:15px;margin:0 6px;vertical-align:middle;filter:brightness(0) invert(1)">`:' ('+esc(k[2])+') '}${k[4]&&D.ic.headshot?`<img src="${D.ic.headshot}" title="headshot" style="height:15px;margin-right:6px;vertical-align:middle;filter:brightness(0) invert(1)">`:''}${esc(k[3])}</div>`).join(''));
põe('ut','<b>Utilitárias usadas</b>'+D.e.filter(e=>e[1]<=t).sort((a,b)=>a[1]-b[1]).map(e=>`<div>${e[1].toFixed(0)}s · ${NOMES[e[0]]} · ${esc(e[5])}</div>`).join(''));
const resta=Math.max(0,Math.ceil(115-t));el('rel').textContent=Math.floor(resta/60)+':'+String(resta%60).padStart(2,'0')}
function ajusta(){for(const col of document.querySelectorAll('.col')){col.style.zoom=1;
const precisa=col.scrollHeight,tem=col.clientHeight;if(precisa>tem&&tem>0)col.style.zoom=Math.max(.55,tem/precisa)}}
addEventListener('resize',ajusta);
function loop(ms){if(on){T=Math.min(T+(ms-antes)/1000*el('v').value,+r.max);r.value=T;desenha();
if(T>=+r.max){on=false;b.textContent='▶'}}antes=ms;requestAnimationFrame(loop)}
b.onclick=()=>{if(T>=+r.max)T=0;on=!on;b.textContent=on?'⏸':'▶'};r.oninput=()=>{T=+r.value;desenha()};
el('marcas').innerHTML=D.k.map(k=>`<i style="left:${100*k[0]/(+r.max||1)}%;background:${(todos[k[5]]||[])[6]==3?'#6f8fd0':'#e3a23c'}"></i>`).join('');
img.onload=()=>{T=Math.min(D.t0,+r.max);r.value=T;recorta();desenha();ajusta();desenha();requestAnimationFrame(loop)};img.src='data:image/png;base64,__IMG__';
</script>"""
