"""Pro live scoreboard for OBS. Run: python scoreboard_pro.py"""
import json, os, socket, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "match_data.json")
LOCK = threading.Lock()
try:
    with open(FILE, encoding="utf-8") as f:
        DB = json.load(f)
except (OSError, ValueError):
    DB = {"rev": 0, "s": None}

COMMON = r"""
const PN={'1st half':'1H','HT':'HT','2nd half':'2H','FT':'FT','ET 1st':'ET1','ET HT':'ET HT','ET 2nd':'ET2','AET':'AET','PENALTIES':'PEN'};
function spots(T,n){let form=T.form||'4-3-3';if(T.pos&&T.pos.length==n&&T.posForm==form)return T.pos.map(a=>a.slice());
 let rows=[1],left=n-1;for(let v of form.split('-').map(Number)){v=Math.min(v||0,left);if(v){rows.push(v);left-=v}}if(left)rows.push(left);
 let out=[];rows.forEach((c,r)=>{for(let j=0;j<c;j++)out.push([Math.round((j+.5)*100/c),Math.round(8+r*82/Math.max(1,rows.length-1))])});return out}

const E=s=>String(s??'').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';');
const ovs=b=>Math.floor(b/6)+'.'+b%6, P=(t,i)=>S.t[t].p[i]||{n:'-',no:''};
const pic=p=>p.img?`<img src="${E(p.img)}">`:'';
const clock=(f,now)=>{let t=Math.floor(f.base+(f.start?now-f.start:0));return String(Math.floor(t/60)).padStart(2,'0')+':'+String(t%60).padStart(2,'0')};
"""

OVERLAY = r"""<!doctype html><meta charset=utf-8><style>
body{margin:0;width:1920px;height:1080px;overflow:hidden;background:transparent;color:#fff;font:700 30px 'Segoe UI',Arial,sans-serif}
div{box-sizing:border-box}.g{background:linear-gradient(#17245c,#0a1033)}.w{background:#fff;color:#0a1033}.y{background:#ffd23f;color:#0a1033}
.row{display:flex;align-items:stretch}.row>div{display:flex;align-items:center;justify-content:center;gap:10px;white-space:nowrap;padding:0 20px}
img{width:54px;height:54px;object-fit:cover;border-radius:50%;background:#fff}
#fb{position:absolute;top:44px;left:60px}#fb .row{height:66px;box-shadow:0 8px 24px #0007}.sc{font-size:44px;min-width:130px}
.goals{display:flex;gap:30px;font-size:22px;text-shadow:0 2px 6px #000;padding:8px}
#cr{position:absolute;left:50px;right:50px;bottom:36px;height:112px;box-shadow:0 8px 30px #0008;border-top:5px solid #ffd23f}
#cr>div{display:block;padding:12px 22px;white-space:nowrap;overflow:hidden}small{font-size:21px;opacity:.85}
.ball{display:inline-block;width:40px;height:40px;line-height:40px;border-radius:50%;background:#fff;color:#0a1033;text-align:center;font-size:19px;margin:4px 3px}
.r4{background:#2bb3ff}.r6{background:#b45cff;color:#fff}.W{background:#e5233d;color:#fff}
#full{position:absolute;left:260px;top:110px;width:1400px;padding:30px 44px;border-top:8px solid #ffd23f;box-shadow:0 20px 60px #000a}
h1{margin:0 0 18px;text-align:center;font-size:46px}table{width:100%;border-collapse:collapse;font-size:27px}td{padding:5px 12px;border-bottom:1px solid #ffffff22}td+td{text-align:right}
.li{display:flex;align-items:center;gap:14px;height:62px;border-bottom:1px solid #ffffff22}.li b{width:50px;color:#ffd23f}
#pop{position:absolute;left:60px;bottom:190px;display:flex;opacity:0;box-shadow:0 10px 40px #000a}#pop.on{animation:p 6s}
#pop img{width:130px;height:130px;border-radius:0}#pop>div{padding:16px 34px;min-width:360px}
@keyframes p{0%{opacity:0;transform:translateX(-80px)}8%,90%{opacity:1;transform:none}100%{opacity:0}}
</style><link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;800&display=swap" rel=stylesheet><style>
body{font-family:'Barlow Condensed','Arial Narrow',sans-serif;font-weight:800;text-transform:uppercase}
#fb{left:0;right:0;top:auto;bottom:40px;width:1240px;margin:auto}#fb.up{bottom:auto;top:56px}
.frame{background:linear-gradient(90deg,#a78bfa,#12c96b 50%,#2f55ff);padding:6px;border-radius:26px;box-shadow:0 14px 40px #000a}
.bar{display:flex;background:#08080c;border-radius:21px;height:88px;align-items:center}
.tm{flex:1;display:flex;align-items:center;justify-content:space-between;padding:0 24px;font-size:52px;height:100%;border-bottom:8px solid}
.tm.b{flex-direction:row-reverse}.fl{width:78px;height:54px;border-radius:9px;object-fit:cover;display:block}
.sb{background:#7ff2d0;color:#08080c;font-size:76px;line-height:100px;width:110px;text-align:center;margin:-6px 3px;border-radius:14px}
.clk{position:absolute;left:0;right:0;top:-50px;margin:auto;width:max-content;display:flex;gap:4px;font-size:36px}
.clk span{background:#fff;color:#08080c;padding:0 18px;border-radius:10px}.clk .ad{background:#e5233d;color:#fff}.clk .pd{background:#2f55ff;color:#fff}
.sco{display:flex;justify-content:space-between;font-size:28px;padding:8px 30px;text-shadow:0 2px 8px #000}.sco div{width:45%}.sco div+div{text-align:right}
.rc{display:inline-block;width:16px;height:24px;background:#e5233d;margin:0 4px;border-radius:3px}
#cr{height:128px;border:6px solid transparent;border-radius:24px;background:linear-gradient(#08080c,#08080c) padding-box,linear-gradient(90deg,#a78bfa,#12c96b,#2f55ff,#ff4a1c) border-box;overflow:hidden}
#cr small{font-size:27px}#cr>div{font-size:34px}#cr .w{color:#08080c;background:#7ff2d0}
#full{left:0;top:0;width:1920px;height:1080px;padding:50px 140px;background:none;border:0;box-shadow:none}
.card{background:#0a0a10f2;border:10px solid;border-image:linear-gradient(135deg,#a78bfa,#12c96b,#2f55ff,#ff4a1c) 1;padding:30px 40px;min-height:940px}
h1{font-size:66px}table{font-size:36px}
.md{display:flex;justify-content:space-around;align-items:center;margin:90px 0;font-size:80px;text-align:center}.md img{width:360px;height:240px;border-radius:30px;object-fit:cover;border:8px solid #fff}
.lu{display:flex;gap:24px}.subs{width:390px;font-size:32px;line-height:1.35}.subs b,.no{color:#7ff2d0;margin-right:10px}
.pitch{position:relative;flex:1;height:800px;background:repeating-linear-gradient(#14713f 0 100px,#17804a 100px 200px);border:4px solid #fff9}
.pl{position:absolute;width:210px;margin-left:-105px;text-align:center}.pl img,.pl i{width:92px;height:92px;border-radius:50%;display:block;margin:auto;border:4px solid #fff}
.pl i{font:800 46px/92px 'Barlow Condensed',sans-serif}.pl span{display:block;background:#fff;color:#08080c;font-size:29px;white-space:nowrap;overflow:hidden}
#pop{left:0;right:0;margin:auto;width:max-content;bottom:240px;border-radius:18px;overflow:hidden;border:5px solid #7ff2d0;font-size:46px}
#pop small{font-size:32px}
</style><style>
#fb,#fb.up{top:44px;left:56px;right:auto;bottom:auto;width:max-content;margin:0}
.ttl{margin:0 auto;width:max-content;background:#08080c;font-size:24px;padding:2px 18px;border-radius:10px 10px 0 0}
.bug{display:flex;align-items:center;gap:8px}.cap{display:flex;align-items:center;gap:10px;background:#08080c;border:4px solid transparent;border-radius:18px;height:66px;padding:0 8px;font-size:40px;background:linear-gradient(#08080c,#08080c) padding-box,linear-gradient(90deg,#ff7b7b,#12c96b,#2f55ff,#a78bfa) border-box}
.cap .fl{width:58px;height:40px}.dot{width:16px;height:16px;border-radius:50%;border:2px solid #fff}
.n{background:#19e6e6;color:#08080c;width:50px;text-align:center;border-radius:8px;font-size:48px;line-height:54px;animation:flip .6s}
.mid{width:44px;height:54px;object-fit:contain;background:#fff;border-radius:8px}
.plus{background:#e5233d;border-radius:12px;font-size:36px;padding:8px 14px;animation:in .5s}
.time{display:flex;justify-content:flex-end;gap:4px;margin:4px 70px 0 0;font-size:34px}.time span{background:#fff;color:#08080c;border-radius:8px;padding:0 14px}.time .x{background:#08080c;color:#19e6e6}
#big{position:absolute;left:0;right:0;bottom:46px;width:1240px;margin:auto;display:none;animation:up .7s cubic-bezier(.2,1.3,.4,1)}
#big .sco div{animation:in .8s .4s both;font-size:34px}
#pop{left:56px;right:auto;margin:0;bottom:210px}#pop.on{animation:side 6s both}
@keyframes side{0%{transform:translateX(-120%);opacity:0}8%,90%{transform:none;opacity:1}100%{transform:translateX(-120%);opacity:0}}
@keyframes up{from{transform:translateY(160px);opacity:0}}@keyframes in{from{transform:translateX(-40px);opacity:0}}@keyframes flip{from{transform:rotateX(90deg)}}
</style><style id=v3>
#full{padding:30px 100px}.card{height:1020px;min-height:0;padding:12px 30px;overflow:hidden}.card h1{margin:0 0 12px;line-height:1.1}
.lu{height:880px}.pitch{height:860px}.subs{width:520px;display:flex;flex-direction:column}.sl{column-count:2;column-gap:20px;font-size:29px;line-height:1.5;flex:1}
.sl div{break-inside:avoid;white-space:nowrap;overflow:hidden}.coach{background:#7ff2d0;color:#08080c;border-radius:10px;padding:8px 16px;font-size:36px}
.cap .fl{width:66px;height:44px;object-fit:cover}.mid{width:54px;height:54px;object-fit:cover;background:none;padding:0}
.bug{position:relative;width:max-content}.plus{position:absolute;left:100%;margin-left:8px}.ttl{margin:0 auto}
#fb{transition:transform .6s,opacity .5s}.n{animation:none}.n.hit{animation:hit .5s 6}
@keyframes hit{50%{background:#fff;transform:scale(1.35);box-shadow:0 0 30px #19e6e6}}
#pop{border:5px solid transparent;background:linear-gradient(#08080c,#08080c) padding-box,linear-gradient(90deg,#ff7b7b,#12c96b,#2f55ff,#a78bfa) border-box}
#pop>div.g{background:#08080c}#pop>div.y{background:#19e6e6!important;color:#08080c!important;display:flex;align-items:center;gap:16px;justify-content:center}
#pop>div.y[style*="#c99700"]::before,#pop>div.y[style*="#c92a3f"]::before{content:'';width:38px;height:54px;border-radius:6px;background:#ffd400;animation:card .9s .3s both}
#pop>div.y[style*="#c92a3f"]::before{background:#e5233d}
#pop>div.y[style*="#168a52"]+div{color:#3dff8b}#pop>div.y[style*="#168a52"]+div small{color:#ff5a6e}
#pop.on>div{animation:in .5s .35s both}
@keyframes card{from{transform:rotateY(180deg) scale(2.2);opacity:0}}
#big[style*="block"]{display:flex!important;flex-direction:column-reverse}
#big .sco{padding:0 20px 10px;align-items:flex-end}#big .sco div{width:46%;background:#000c;border-radius:14px;padding:10px 24px;font-size:40px;line-height:1.3}
#big .sco div:empty{visibility:hidden}
</style><style>
.cap{position:relative}.rcs{position:absolute;top:-32px;display:flex}.rcs.r0{left:14px}.rcs.r1{right:14px}.rc{width:18px;height:28px;border:2px solid #fff}
.cap>span:not(.rcs):not(.fl){min-width:96px;text-align:center}.ttl{white-space:nowrap}
.tm{margin:0 16px;border-bottom-width:6px!important;height:74px!important;padding:0 8px!important}
.subs{width:430px}.sl{column-count:1;line-height:1.2}
.md{align-items:flex-start}.md>div{width:460px}.md>div[style]{width:100px;line-height:256px}
.md img,.md .fl{display:block;width:360px;height:240px;margin:0 auto 24px;border:8px solid #fff;border-radius:30px;box-sizing:border-box;object-fit:cover}
.stg{text-align:center;color:#7ff2d0;font-size:48px}
</style><style>
#pop{height:180px;align-items:stretch;border-radius:22px;font-family:'Barlow Condensed','Arial Narrow',sans-serif}
#pop .ph{width:170px;height:170px;flex:none;object-fit:cover;border-radius:0;background:#222;display:flex;align-items:center;justify-content:center;font-size:88px}
#pop>.pb{min-width:520px;background:#08080c;display:flex;flex-direction:column;justify-content:center;gap:6px;padding:0 30px}
#pop>div.ph{min-width:0;padding:0}
.pk{display:flex;align-items:center;gap:12px;font-size:34px;line-height:1;color:#19e6e6;letter-spacing:3px}
.pk i{width:24px;height:34px;border-radius:4px;background:#ffd400;animation:card .9s .3s both}.pk i.r{background:#e5233d}
.pn{display:flex;align-items:center;gap:14px;font-size:64px;line-height:1.05;white-space:nowrap}
.pn b{background:#19e6e6;color:#08080c;border-radius:8px;padding:0 12px;min-width:44px;text-align:center;font-size:50px}
.pm{display:flex;justify-content:space-between;align-items:center;gap:30px;font-size:34px;line-height:1.1;color:#cfd3ee;white-space:nowrap}
.pm span:last-child:not(:first-child){background:#fff;color:#08080c;border-radius:8px;padding:0 14px}
.pio{font-size:50px;line-height:1.15;white-space:nowrap}.pin{color:#3dff8b}.pout{color:#ff5a6e}
</style><style>
.lh{display:flex;align-items:center;justify-content:center;gap:24px;font-size:66px;height:92px}.lh .fl{width:108px;height:72px;object-fit:cover}
.lh em{font-style:normal;background:#7ff2d0;color:#08080c;border-radius:12px;padding:0 20px;font-size:48px}
.lw{display:flex;gap:24px;height:890px}.lp{width:430px;display:flex;flex-direction:column;overflow:hidden}
.lp .coach{margin-bottom:10px}.lr{display:flex;align-items:center;gap:10px;border-bottom:1px solid #ffffff1c;white-space:nowrap;line-height:1.18}
.lr .no{width:44px;margin:0}.lr.gone{opacity:.55}.lr .mk{margin-left:auto}
.fp{position:relative;flex:1;border-radius:18px;background:repeating-linear-gradient(#116a3a 0 89px,#157a44 89px 178px);overflow:hidden}
.fp svg{position:absolute;inset:0;width:100%;height:100%}
.in{position:absolute;left:7%;right:7%;top:8%;bottom:8%}
.pc{position:absolute;transform:translate(-50%,-50%);width:200px;text-align:center;animation:pin .5s both}
.pc .av{position:relative;width:96px;height:96px;margin:auto}.pc .av>img,.pc .av>i{width:96px;height:96px;box-sizing:border-box;border-radius:50%;border:4px solid #fff;display:block;object-fit:cover;font:800 48px/88px 'Barlow Condensed',sans-serif;font-style:normal}
.pc .nm{display:inline-block;max-width:200px;overflow:hidden;white-space:nowrap;background:#08080ce6;border-bottom:4px solid;border-radius:8px;padding:0 12px;font-size:28px;margin-top:4px}
.nm b{color:#7ff2d0;margin-right:8px}.out .av>img,.out .av>i{filter:grayscale(1);opacity:.5}
.tag{position:absolute;font-size:22px;line-height:1.3;background:#08080c;border-radius:8px;padding:0 6px;white-space:nowrap}
.tl{right:70px;top:-4px}.tr{left:70px;top:-4px}.bl{right:70px;bottom:-2px}.br{left:70px;bottom:-2px}
.yc,.rd{display:inline-block;width:18px;height:25px;border-radius:3px;background:#ffd400;vertical-align:middle;margin:0 2px}.rd{background:#e5233d}
.up{color:#3dff8b}.dn{color:#ff5a6e}
@keyframes pin{from{opacity:0;scale:.3}}
</style><style>
.pc .nm{max-width:none;overflow:visible;position:relative;left:50%;transform:translateX(-50%)}
.duo{position:relative;height:720px;border-radius:18px;background:repeating-linear-gradient(90deg,#116a3a 0 108px,#157a44 108px 216px);overflow:hidden}
.duo svg{position:absolute;inset:0;width:100%;height:100%}
.dh{display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;font-size:54px}.dh>div{display:flex;align-items:center;gap:18px}.dh .fl{width:90px;height:60px;object-fit:cover}
.dh em{font-style:normal;font-size:36px;background:#7ff2d0;color:#08080c;border-radius:10px;padding:0 14px}
.db{display:flex;gap:30px;margin-top:12px}.db>div{flex:1;font-size:25px;line-height:1.35;height:150px;overflow:hidden}.db b{color:#7ff2d0;margin-right:5px}.db span{display:inline-block;margin-right:20px}
#pen{position:absolute;left:0;right:0;margin:auto;bottom:40px;width:1100px;display:none;animation:up .7s both;font-family:'Barlow Condensed','Arial Narrow',sans-serif}
.ph2{text-align:center;font-size:36px;letter-spacing:4px;color:#19e6e6;background:#08080c;width:max-content;margin:auto;padding:2px 34px;border-radius:14px 14px 0 0}
.pr2{display:flex;align-items:center;gap:20px;height:84px;padding:0 24px;font-size:46px;background:#08080c}.pr2 .fl{width:72px;height:48px;object-fit:cover}.pr2 .tn{width:330px;white-space:nowrap;overflow:hidden}
.ks{display:flex;gap:12px;flex:1}.ks i{width:46px;height:46px;border-radius:50%;border:3px solid #ffffff55;font:800 30px/46px sans-serif;text-align:center}
.ks i.g{background:#12b45c;border-color:#fff}.ks i.x{background:#e5233d;border-color:#fff}.ks i.new{animation:card .7s both}
.pr2 .tot{background:#7ff2d0;color:#08080c;border-radius:10px;width:80px;text-align:center}
.pf{text-align:center;background:#19e6e6;color:#08080c;font-size:36px;padding:4px;border-radius:0 0 14px 14px}
</style><style>.ks i.sv{background:#ff9f1c;border-color:#fff}
.wd{width:max-content;margin:0 auto 18px;font-size:110px;line-height:1.1;padding:0 50px;border-radius:20px;background:#e5233d;border:6px solid #fff;animation:wd 4s both}
.wd.goal{background:#12b45c}.wd.save{background:#ff9f1c}
@keyframes wd{0%{opacity:0;transform:scale(2)}10%,80%{opacity:1;transform:none}100%{opacity:0}}</style><style>
.ttl{font-size:21px;padding:2px 12px}.rcs{gap:0}.rc{width:14px;margin:0 2px}
.time{display:block;position:relative;height:46px;margin:4px 0 0;font-size:34px}
.time span{position:absolute;top:0;height:44px;line-height:44px;white-space:nowrap;padding:0;text-align:center;border-radius:8px}
.time .tm0{left:calc(50% - 64px);width:128px;background:#fff;color:#08080c;font-variant-numeric:tabular-nums}
.time .pl2{right:calc(50% + 68px);min-width:68px;padding:0 10px;background:#08080c;color:#19e6e6}
.time .ov{left:calc(50% + 68px);width:128px;background:#e5233d;color:#fff;font-variant-numeric:tabular-nums}
</style><style>
.scb{display:flex;justify-content:space-between;align-items:stretch;padding:0 22px;margin-bottom:10px}
.scb section{width:47%;background:#08080ce8;border-radius:16px;border-top:6px solid #7ff2d0;padding:8px 20px;box-sizing:border-box;display:flex;flex-direction:column;justify-content:flex-end}
.scb p{display:flex;align-items:center;gap:16px;margin:0;height:56px;font-size:40px;border-bottom:1px solid #ffffff1f;animation:in .6s both}
.scb p:last-child{border:0}.scb span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.scb b{margin-left:auto;color:#7ff2d0;white-space:nowrap}
.scb .s1 p{flex-direction:row-reverse}.scb .s1 b{margin-left:0;margin-right:auto}
.ball2{width:36px;height:36px;flex:none}
</style><style>.hr{display:flex;align-items:center;border-top:1px solid #ffffff1f;padding:0 24px}.hr>b{width:70px;text-align:center;color:#19e6e6}
.hc{flex:1;display:flex;align-items:center;gap:16px}.hc.c0{justify-content:flex-end}.hc.c1{flex-direction:row-reverse;justify-content:flex-end}.hc .ks{flex:none}
.hr .ks i{width:36px;height:36px;line-height:32px;font-size:24px}.pr2 .sp{width:0}.pr2 .tn{flex:none}
.pr2 .ks{justify-content:center}</style><style>.pr2 .tn.r{text-align:right}
.win{position:relative;text-align:center;overflow:hidden;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:14px}
.win .cup{width:130px;height:130px;object-fit:cover;border-radius:20px}.win .wf{width:450px;height:300px;object-fit:cover;border-radius:30px;border:10px solid #fff;animation:pin .9s both}
.win .wt{font-size:46px;letter-spacing:14px;color:#19e6e6}.win .wn{font-size:150px;line-height:1.1;animation:up .9s .3s both}
.win .ws{font-size:54px;background:#fff;color:#08080c;border-radius:16px;padding:2px 40px}.win .wg{font-size:34px;color:#cfd3ee}
.cf{position:absolute;top:-40px;width:16px;height:30px;animation:fall 4s linear infinite}
.win>*:not(.cf){position:relative;z-index:1}
@keyframes fall{to{transform:translateY(1100px) rotate(720deg)}}</style><style>
.wx{position:relative;height:1020px;overflow:hidden;border-radius:36px;border:6px solid transparent;background:radial-gradient(ellipse at 50% 38%,var(--c) -30%,#0b0d1c 68%) padding-box,linear-gradient(120deg,#ffe58a,#b8860b,#fff3c4,#b8860b,#ffe58a) border-box;box-shadow:0 30px 90px #000c;animation:wxin .7s both}
.wx .rays{position:absolute;left:50%;top:400px;width:2600px;height:2600px;margin:-1300px 0 0 -1300px;background:repeating-conic-gradient(#ffd76a1c 0 7deg,transparent 7deg 18deg);border-radius:50%;animation:spin 40s linear infinite}
.wx>*:not(.rays):not(.cf){position:relative;z-index:2}.wx .cf{z-index:1;width:12px;height:24px;border-radius:3px}
.wtop{display:flex;justify-content:center;align-items:center;gap:24px;padding-top:28px;font-size:40px;letter-spacing:6px;color:#ffe9a8;animation:drop .7s .2s both}.wtop img{width:96px;height:96px;border-radius:18px;object-fit:cover}
.wflag{width:520px;height:330px;margin:30px auto 0;border-radius:28px;padding:8px;background:linear-gradient(135deg,#fff3c4,#c8951a,#fff3c4);box-shadow:0 0 90px #ffd76a88;overflow:hidden;animation:pop2 .9s .35s cubic-bezier(.2,1.6,.4,1) both}
.wflag>*:first-child{display:block;width:100%;height:100%;border-radius:21px;object-fit:cover}
.wflag i{position:absolute;top:-20%;left:-40%;width:22%;height:140%;background:#ffffff66;transform:skewX(-20deg);animation:shine 3s 1.4s infinite}
.wlab{text-align:center;font-size:56px;letter-spacing:26px;color:#ffd76a;margin-top:24px;padding-left:26px;animation:drop .7s .7s both}
.wname{text-align:center;font-size:160px;line-height:1;white-space:nowrap;text-shadow:0 6px 0 #00000066,0 0 50px #ffd76a66;animation:pop2 .8s .85s both}
.wres{display:flex;justify-content:center;align-items:center;gap:22px;width:max-content;margin:22px auto 0;padding:12px 30px;background:#05060ee6;border-radius:22px;border:2px solid #ffd76a66;font-size:48px;animation:up .7s 1.1s both}
.wres img,.wres .fl{width:78px;height:52px;border-radius:8px;object-fit:cover}.wres b{background:#fff;color:#08080c;border-radius:12px;padding:0 24px;font-size:58px}
.wpen{width:max-content;margin:12px auto 0;background:#ffd76a;color:#08080c;border-radius:30px;padding:2px 30px;font-size:34px;animation:up .7s 1.25s both}
.wsc{display:flex;flex-wrap:wrap;justify-content:center;gap:14px;margin:16px 60px 0;font-size:32px}.wsc span{background:#ffffff1f;border-radius:30px;padding:4px 24px;animation:up .6s 1.4s both}
@keyframes spin{to{transform:rotate(360deg)}}@keyframes shine{0%{left:-40%}45%,100%{left:130%}}
@keyframes pop2{from{opacity:0;transform:scale(.4)}}@keyframes drop{from{opacity:0;transform:translateY(-50px)}}@keyframes wxin{from{opacity:0;transform:scale(.94)}}
</style><style>
.wx{background:#08080c8c;border:0;box-shadow:none}
.wx::before{content:'';position:absolute;inset:0;border-radius:36px;padding:8px;background:linear-gradient(120deg,#ff7b7b,#12c96b,#2f55ff,#a78bfa);-webkit-mask:linear-gradient(#000 0 0) content-box,linear-gradient(#000 0 0);-webkit-mask-composite:xor;mask-composite:exclude;z-index:3}
.wx .rays{background:repeating-conic-gradient(#19e6e60d 0 7deg,transparent 7deg 18deg)}
.wtop{color:#fff;width:max-content;margin:24px auto 0;padding:10px 34px;background:#08080ce6;border-radius:20px}.wtop img{width:80px;height:80px}
.wflag{background:linear-gradient(135deg,#ff7b7b,#12c96b,#2f55ff,#a78bfa);box-shadow:0 16px 50px #000a;margin-top:24px}
.wlab{width:max-content;margin:22px auto 8px;font-size:46px;letter-spacing:18px;padding:0 24px 0 42px;background:#19e6e6;color:#08080c;border-radius:12px}
.wname{text-shadow:0 4px 0 #000,0 0 24px #000}
.wres{background:#08080cee;border:5px solid transparent;background:linear-gradient(#08080c,#08080c) padding-box,linear-gradient(90deg,#ff7b7b,#12c96b,#2f55ff,#a78bfa) border-box}
.wres b{background:#7ff2d0}.wpen{background:#19e6e6}.wsc span{background:#08080cd9}
</style><div id=fb></div><div id=cr class="g row"></div><div id=full class=g></div><div id=pop></div><script>""" + COMMON + r"""
let S,rev=-1,off=0,last=null;
const badge=t=>`<div style="background:${E(S.t[t].c)}">${pic({img:S.t[t].logo})}${E(S.t[t].s)}</div>`;
const balls=a=>a.map(x=>`<span class="ball ${x=='4'?'r4':x=='6'?'r6':x[0]=='W'&&x!='Wd'&&!x.startsWith('Wd')?'W':''}">${E(x)}</span>`).join('');
function football(){let f=S.f;
 let goals=t=>`<div>${f.ev.filter(e=>e.k=='Goal'&&e.t==t).map(e=>E(e.n)+' '+e.m+"'").join(', ')}</div>`;
 fb.innerHTML=`<div class=row>${badge(0)}<div class="w sc">${f.g[0]} - ${f.g[1]}</div>${badge(1)}<div class=y>${clock(f,Date.now()/1000+off)}${f.add?' +'+f.add:''}</div><div class=g>${E(f.period)}</div></div><div class=goals>${goals(0)}${goals(1)}</div>`}
function cricket(){let c=S.c,i=c.i[c.inn],t=c.inn?1-c.first:c.first,crr=i.b?(i.r*6/i.b).toFixed(2):'0.00',left=c.overs*6-i.b,need=c.inn?c.i[0].r+1-i.r:0;
 let bat=(x,on)=>x==null?'<br>':`${on?'▶ ':''}${E(P(t,x).n)} <b>${i.bat[x]?.r||0}</b> <small>(${i.bat[x]?.b||0})</small><br>`;
 let w=i.bw==null?null:i.bowl[i.bw]||{r:0,w:0,b:0};
 cr.innerHTML=`${badge(t).replace('<div ','<div class=x ')}<div class=w style="font-size:46px;text-align:center">${i.r}/${i.w}<br><small>${ovs(i.b)} / ${c.overs} ov</small></div>
 <div style="width:420px">${bat(i.s,1)}${bat(i.ns,0)}</div><div style="width:330px">${w?E(P(1-t,i.bw).n)+`<br>${w.w}-${w.r} <small>(${ovs(w.b)})</small>`:''}</div>
 <div style="flex:1">${balls((i.ov[i.ov.length-1]||[]).slice(-9))}<br><small>CRR ${crr}${c.inn?` &nbsp; Need ${Math.max(0,need)} off ${left} &nbsp; RRR ${left?(Math.max(0,need)*6/left).toFixed(2):'-'}`:''}</small></div>`;
 cr.querySelector('.x').style.cssText+=';display:flex;align-items:center;font-size:38px'}
function full(){let k=S.screen,h='';
 if(k=='lineup'){let n=S.sport=='cricket'?11:11;h=`<h1>Line-ups</h1><div class=row>${[0,1].map(t=>`<div style="display:block;width:50%"><h1 style="background:${E(S.t[t].c)}">${E(S.t[t].n)}</h1>${S.t[t].p.slice(0,n).map(p=>`<div class=li><b>${E(p.no)}</b>${pic(p)}${E(p.n)}</div>`).join('')}</div>`).join('')}</div>`}
 if(k=='stats'){let f=S.f;h=`<h1>${E(S.t[0].n)} ${f.g[0]} - ${f.g[1]} ${E(S.t[1].n)}</h1><table>`+Object.entries({'Possession %':[f.poss,100-f.poss],...f.st}).map(([n,v])=>`<tr><td style="font-size:40px">${v[0]}</td><td style="text-align:center">${n}</td><td style="font-size:40px">${v[1]}</td></tr>`).join('')+'</table>'}
 if(k=='card'||k=='bowling'){let c=S.c,i=c.i[c.inn],t=c.inn?1-c.first:c.first,bt=k=='card';
  h=`<h1>${E(S.t[bt?t:1-t].n)} ${bt?'batting':'bowling'}: ${i.r}/${i.w} (${ovs(i.b)})</h1><table><tr><td>Player<td>${bt?'R<td>B<td>4s<td>6s<td>SR':'O<td>R<td>W<td>Econ'}</tr>`
  +(bt?i.order.map(x=>{let b=i.bat[x];return `<tr><td>${E(P(t,x).n)} <small>${E(b.out||'not out')}</small><td>${b.r}<td>${b.b}<td>${b.f}<td>${b.x}<td>${b.b?(b.r*100/b.b).toFixed(1):'-'}</tr>`}).join('')+`<tr><td>Extras<td>${i.ex}</tr>`
  :Object.entries(i.bowl).map(([x,b])=>`<tr><td>${E(P(1-t,x).n)}<td>${ovs(b.b)}<td>${b.r}<td>${b.w}<td>${b.b?(b.r*6/b.b).toFixed(2):'-'}</tr>`).join(''))+'</table>'}
 if(k=='overs'){let i=S.c.i[S.c.inn],r=i.ovr,m=Math.max(6,...r);h=`<h1>Runs per over</h1><div class=row style="height:520px;align-items:flex-end">${r.map((v,n)=>`<div style="display:block;padding:0 4px;flex:1;text-align:center">${v}<div class=y style="height:${v/m*420}px"></div><small>${n+1}</small></div>`).join('')}</div>`}
 if(k=='target'){let c=S.c,a=c.i[0];h=`<h1>${E(S.t[c.first].n)} ${a.r}/${a.w} (${ovs(a.b)})</h1><h1 style="font-size:90px;color:#ffd23f">Target ${a.r+1}</h1><h1>${E(S.t[1-c.first].n)} need ${a.r+1} runs in ${c.overs} overs</h1>`}
 return h}
function draw(){if(!S||!S.sport){fb.innerHTML='';cr.style.display=full_.style.display='none';return}
 let bar=S.show&&S.screen=='bar',h=S.show&&!bar?full():'';
 fb.style.display=bar&&S.sport=='football'?'block':'none';cr.style.display=bar&&S.sport=='cricket'?'flex':'none';
 full_.style.display=h?'block':'none';if(full_.h!==h){full_.innerHTML=h;full_.h=h}
 if(bar)S.sport=='football'?football():cricket()}
const full_=document.getElementById('full');
async function poll(){try{let d=await(await fetch('/state?rev='+rev)).json();off=d.now-Date.now()/1000;
 if(d.rev!=rev){rev=d.rev;S=d.s;let p=S&&S.pop;if(p&&last!==null&&p.id!=last){popCard(p);pop.className='';pop.offsetWidth;pop.className='on'}last=p?p.id:0}
 draw()}catch(e){}setTimeout(poll,400)}
const flag=T=>T.logo?`<img class=fl src="${E(T.logo)}">`:`<span class=fl style="background:${E(T.c)}"></span>`;
football=function(){let f=S.f,n=Date.now()/1000+off,sec=Math.floor(f.base+(f.start?n-f.start:0)),lim={'1st half':2700,'2nd half':5400,'ET 1st':6300,'ET 2nd':7200}[f.period];
 let mm=v=>String(Math.floor(v/60)).padStart(2,'0')+':'+String(v%60).padStart(2,'0');
 let over=lim&&sec>lim;
 let tm=(t,c)=>`<div class="tm ${c}" style="border-color:${E(S.t[t].c)}">${flag(S.t[t])}<span>${E(S.t[t].n)} ${'<i class=rc></i>'.repeat(f.st['Red cards'][t])}</span></div>`;
 let g=t=>`<div>${f.ev.filter(e=>e.k=='Goal'&&e.t==t).map(e=>E(e.n)+' '+e.m+"'").join(' &nbsp; ')}</div>`;
 fb.className=S.pos=='top'?'up':'';
 fb.innerHTML=`<div class=clk><span>${over?mm(lim):mm(sec)}</span>${over?`<span>+${mm(sec-lim)}</span>`:''}${f.add?`<span class=ad>+${f.add}</span>`:''}<span class=pd>${E(f.period)}</span></div><div class=frame><div class=bar>${tm(0,'a')}<div class=sb>${f.g[0]}</div><div class=sb>${f.g[1]}</div>${tm(1,'b')}</div></div><div class=sco>${g(0)}${g(1)}</div>`};
const oldFull=full;
full=function(){let k=S.screen,n=S.n||11;
 if(k=='intro')return `<div class=card><h1>${E(S.title||'Match day')}</h1><div class=md>${[0,1].map(t=>`<div>${flag(S.t[t])}<br>${E(S.t[t].n)}</div>`).join('<div style="color:#7ff2d0">V</div>')}</div><h1>${E(S.venue||'')}</h1></div>`;
 if(k=='lu0'||k=='lu1'){let t=+k[2],T=S.t[t],form=(T.form||'4-3-3').split('-').map(Number).filter(x=>x>0),rows=[1,...form],i=0,h='';
  if(S.sport=='cricket')rows=[3,4,4,4].map(x=>x);
  let xi=T.p.slice(0,n),used=0,list=[];for(let r of rows){if(used>=xi.length)break;r=Math.min(r,xi.length-used);list.push(r);used+=r}if(used<xi.length)list.push(xi.length-used);
  list.forEach((c,r)=>{for(let j=0;j<c;j++){let q=xi[i++];h+=`<div class=pl style="left:${(j+1)*100/(c+1)}%;bottom:${2+r*(96/list.length)}%">${q.img?`<img src="${E(q.img)}">`:`<i style="background:${E(T.c)}">${E(q.no)}</i>`}<span><b style="color:#2f55ff">${E(q.no)}</b> ${E(q.n)}${T.cap==q.n?' (C)':''}</span></div>`}});
  return `<div class=card><h1>${E(T.n)} ${S.sport=='football'?E(T.form||'4-3-3'):'playing '+n}</h1><div class=lu><div class=subs><b>Substitutes</b><br>${T.p.slice(n).map(q=>`<span class=no>${E(q.no)}</span>${E(q.n)}<br>`).join('')}<br><b>Coach</b><br>${E(T.coach||'-')}</div><div class=pitch>${h}</div></div></div>`}
 let h=oldFull();return h&&`<div class=card>${h}</div>`};
setInterval(()=>{if(S&&S.sport=='football'&&S.screen=='bar')football()},250);

const big=document.createElement('div');big.id='big';document.body.appendChild(big);
let bigT=0,seen=null,h1_='',h2_='';
football=function(){let f=S.f,sec=Math.floor(f.base+(f.start?Date.now()/1000+off-f.start:0)),lim={'1st half':2700,'2nd half':5400,'ET 1st':6300,'ET 2nd':7200}[f.period],over=lim&&sec>lim;
 let mm=v=>String(Math.floor(v/60)).padStart(2,'0')+':'+String(v%60).padStart(2,'0');
 let cards=t=>`<span class="rcs r${t}">${'<i class=rc></i>'.repeat(f.st['Red cards'][t])}</span>`;
 let side=t=>{let a=[flag(S.t[t]),`<i class=dot style="background:${E(S.t[t].c)}"></i>`,`<span>${E(S.t[t].s)}</span>${cards(t)}`];return (t?a.reverse():a).join('')};
 let a=`${S.title||S.stage?`<div class=ttl>${E([S.title,S.stage].filter(x=>x).join(' · '))}</div>`:''}<div class=bug><div class=cap>${side(0)}<b class=n>${f.g[0]}</b>${S.logo?`<img class=mid src="${E(S.logo)}">`:'<em>-</em>'}<b class=n>${f.g[1]}</b>${side(1)}</div>${f.add&&!['HT','FT','ET HT','AET','PENALTIES'].includes(f.period)?`<div class=plus>+${f.add}</div>`:''}</div>`;
 let lab=PN[f.period]||f.period,stop=['HT','FT','ET HT','AET','PENALTIES'].includes(f.period);
 let clk=stop?`<div class=time><span class=tm0>${lab}</span></div>`:`<div class=time><span class=pl2>${lab}</span><span class=tm0>${over?mm(lim):mm(sec)}</span>${over?`<span class=ov>+${mm(sec-lim)}</span>`:''}</div>`;
 if(a!==h1_||!fb.firstChild){h1_=a;fb.innerHTML=a+'<div></div>'}fb.lastChild.innerHTML=clk;fb.className=''};
function bigBar(){if(!S||!S.sport)return;let p=S.pop,id=p?p.id:0;
 if(seen!==null&&id!==seen&&p&&p.a=='GOAL!')bigT=0;seen=id;
 document.getElementById('pop').style.visibility='visible';
 let on=S.sport=='football'&&S.show&&S.screen=='bar'&&(S.big||Date.now()<bigT);big.style.display=on?'block':'none';if(!on)return;
 let f=S.f,tm=(t,c)=>`<div class="tm ${c}" style="border-color:${E(S.t[t].c)}">${flag(S.t[t])}<span>${E(S.t[t].n)}</span></div>`;
 const ball='<svg class=ball2 viewBox="0 0 40 40"><circle cx="20" cy="20" r="18.5" fill="#fff" stroke="#08080c" stroke-width="2"/><path fill="#08080c" d="M20 13l6.7 4.9-2.6 7.9h-8.2l-2.6-7.9zM15.5 2.6h9L20 7zM36.6 13l1.8 8-5.6-2.6zM30 35.5l-8 2.8 2.6-5.9zM10 35.5l5.4-3.1 2.6 5.9zM3.4 13l3.8 5.4L1.6 21z"/><path stroke="#08080c" stroke-width="1.6" d="M20 13V7M26.7 17.9l6.1.5M24.1 25.8l.5 6.6M15.9 25.8l-.5 6.6M13.3 17.9l-6.1.5"/></svg>';
 const all=f.ev.filter(e=>e.k=='Goal'&&e.n);
 let g=t=>{let by=new Map();all.filter(e=>e.t==t).forEach(e=>by.set(e.n,[...(by.get(e.n)||[]),e.m+"'"]));
  return `<section class="s${t}">${[...by].map(([n,ms],i)=>`<p style="animation-delay:${.3+i*.12}s">${ball}<span>${E(n)}</span><b>${ms.join(', ')}</b></p>`).join('')}</section>`};
 let h=`<div class=frame><div class=bar>${tm(0,'a')}<div class=sb>${f.g[0]}</div><div class=sb>${f.g[1]}</div>${tm(1,'b')}</div></div>${all.length?`<div class=scb>${g(0)}${g(1)}</div>`:""}`;
 if(h!==h2_){h2_=h;big.innerHTML=h}}
setInterval(bigBar,250);

const prevFull=full;
full=function(){let h=prevFull();if(S.screen!='lu0'&&S.screen!='lu1')return h;
 let T=S.t[+S.screen[2]],bench=T.p.slice(S.n||11),box=document.createElement('div');box.innerHTML=h;
 box.querySelector('.subs').innerHTML=`<div class=coach>Coach: ${E(T.coach||'-')}</div><b style="font-size:38px;margin:14px 0">Substitutes</b><div class=sl>${bench.map(q=>`<div><span class=no>${E(q.no)}</span>${E(q.n)}</div>`).join('')}</div>`;
 return box.innerHTML};
const prevFootball=football;let oldG=null;
football=function(){prevFootball();let g=S.f.g.slice();
 if(oldG)g.forEach((v,t)=>{if(v!==oldG[t]){let el=fb.querySelectorAll('.n')[t];if(el){el.classList.remove('hit');el.offsetWidth;el.classList.add('hit')}}});oldG=g};
setInterval(()=>{let on=big.style.display=='block';fb.style.opacity=on?0:1;fb.style.transform=on?'translateY(-160px)':'none';
 document.getElementById('pop').style.bottom=on?'440px':''},200);

const full4=full;
full=function(){let h=full4();if(!h)return h;let box=document.createElement('div');box.innerHTML=h;
 let sl=box.querySelector('.sl');if(sl)sl.style.fontSize=Math.min(36,Math.floor(700/(1.2*Math.max(1,sl.children.length))))+'px';
 if(S.screen=='intro'&&S.stage)box.querySelector('h1').insertAdjacentHTML('afterend',`<div class=stg>${E(S.stage)}</div>`);
 return box.innerHTML};

function popCard(p){let box=document.getElementById('pop');
 let num=(p.b||'').match(/^(\d+)\s+(.*)/),tm=(p.d||'').match(/^(.*?)\s+(\d+\+?\d*')$/);
 let photo=p.img?`<img class=ph src="${E(p.img)}">`:`<div class=ph style="background:${E(p.c)}">${num?E(num[1]):''}</div>`;
 let body;
 if(p.a=='SUB')body=`<div class=pk>SUBSTITUTION</div><div class="pio pin">${E(p.b)}</div><div class="pio pout">${E(p.d)}</div>`;
 else{let icon=p.a.includes('RED')?'<i class=r></i>':p.a.includes('YELLOW')?'<i></i>':'';
  body=`<div class=pk>${icon}${E(p.a)}</div><div class=pn>${num?`<b>${E(num[1])}</b>`:''}${E(num?num[2]:p.b)}</div><div class=pm>${tm?`<span>${E(tm[1])}</span><span>${E(tm[2])}</span>`:`<span>${E(p.d)}</span>`}</div>`}
 box.innerHTML=photo+`<div class=pb>${body}</div>`}

function marks(t,n){let ev=S.sport=='football'?S.f.ev.filter(e=>e.t==t):[],of=k=>ev.filter(e=>e.k==k&&e.n==n);
 let inn=of('Sub')[0],off_=ev.find(e=>e.k=='Sub'&&e.out==n),g=of('Goal').length;
 return{goal:g?'⚽'+(g>1?'×'+g:''):'',card:(of('Yellow card').length?'<i class=yc></i>'.repeat(of('Yellow card').length):'')+(of('Red card').length?'<i class=rd></i>':''),
  up:inn?`<span class=up>▲${inn.m}'</span>`:'',dn:off_?`<span class=dn>▼${off_.m}'</span>`:'',red:of('Red card').length>0}}
const full6=full;
full=function(){if(S.screen!='lu0'&&S.screen!='lu1')return full6();
 let t=+S.screen[2],T=S.t[t],n=S.n||11,xi=T.p.slice(0,n),bench=T.p.slice(n),pos=spots(T,xi.length);
 let players=xi.map((q,i)=>{let k=marks(t,q.n),tag=(c,v)=>v?`<span class="tag ${c}">${v}</span>`:'';
  return `<div class="pc ${k.red?'out':''}" style="left:${pos[i][0]}%;top:${100-pos[i][1]}%;animation-delay:${i*.06}s"><div class=av>${q.img?`<img src="${E(q.img)}">`:`<i style="background:${E(T.c)}">${E(q.no)}</i>`}${tag('tl',k.card)}${tag('tr',k.goal)}${tag('br',k.up)}</div><span class=nm style="border-color:${E(T.c)}"><b>${E(q.no)}</b>${E(q.n)}${T.cap==q.n?' (C)':''}</span></div>`}).join('');
 let fs=Math.min(36,Math.floor(680/(1.3*Math.max(1,bench.length))));
 let rows=bench.map(q=>{let k=marks(t,q.n);return `<div class="lr ${k.dn?'gone':''}"><span class=no>${E(q.no)}</span>${E(q.n)}<span class=mk>${k.goal} ${k.card} ${k.up} ${k.dn}</span></div>`}).join('');
 return `<div class=card><div class=lh>${flag(T)}<span>${E(T.n)}</span><em>${E(S.sport=='football'?T.form||'4-3-3':'Playing '+n)}</em></div><div class=lw><div class=lp><div class=coach>Coach: ${E(T.coach||'-')}</div><b style="font-size:38px;color:#7ff2d0">Substitutes</b><div style="font-size:${fs}px">${rows}</div></div>
 <div class=fp><svg viewBox="0 0 100 100" preserveAspectRatio="none" fill="none" stroke="#ffffff66" stroke-width="2"><g vector-effect="non-scaling-stroke"><path vector-effect="non-scaling-stroke" d="M2 2H98V98H2ZM2 50H98M28 2V16H72V2M28 98V84H72V98M40 2V7H60V2M40 98V93H60V98"/><ellipse vector-effect="non-scaling-stroke" cx="50" cy="50" rx="10" ry="12"/></g></svg><div class=in>${players}</div></div></div></div>`};

const short=q=>{let a=q.n.trim().split(/\s+/);return a.length>1&&!/^\d+$/.test(a[a.length-1])?{...q,n:a.slice(1).join(' '),s:1}:q};
function fit(q,w,cap){let n=q.n+(cap?' (C)':''),w2=String(q.no).length*16+30;if((w-w2)/(n.length*.58)<22&&!q.s){let a=q.n.trim().split(/\s+/);if(a.length>1&&!/\d$/.test(n.replace(" (C)","")))n=a[0][0]+'. '+a.slice(1).join(' ')+(cap?' (C)':'')}
 return{n,size:Math.max(17,Math.min(28,Math.floor((w-w2)/(n.length*.58))))}}
const label=(q,T,w)=>{let f=fit(q,w,T.cap==q.n||(T.cap||'').endsWith(' '+q.n));return `<span class=nm style="border-color:${E(T.c)};font-size:${f.size}px"><b>${E(q.no)}</b>${E(f.n)}</span>`};
const full7=full;
full=function(){
 if(S.sport=='football'&&(S.screen=='lu0'||S.screen=='lu1')){let box=document.createElement('div');box.innerHTML=full7();let t=+S.screen[2],T=S.t[t],xi=T.p.slice(0,S.n||11),pos=spots(T,xi.length);
  box.querySelectorAll('.pc').forEach((el,i)=>{let row=pos.filter(a=>Math.abs(a[1]-pos[i][1])<9).length;el.querySelector('.nm').outerHTML=label(xi[i],T,Math.min(300,Math.floor(1000/row)-10))});return box.innerHTML}
 if(S.sport!='football'||S.screen!='lineup')return full7();
 let n=S.n||11;
 let players=[0,1].map(t=>{let T=S.t[t],xi=T.p.slice(0,n),pos=spots(T,xi.length),lines=new Set(pos.map(a=>a[1])).size,w=Math.max(130,Math.min(170,Math.floor(590/Math.max(1,lines-1))-12));
  return xi.map((q,i)=>{let k=marks(t,q.n),x=t?95-pos[i][1]*.44:5+pos[i][1]*.44,y=8+(t?100-pos[i][0]:pos[i][0])*.84,tag=(c,v)=>v?`<span class="tag ${c}">${v}</span>`:'';
   return `<div class="pc ${k.red?'out':''}" style="left:${x}%;top:${y}%;animation-delay:${i*.05}s"><div class=av>${q.img?`<img src="${E(q.img)}">`:`<i style="background:${E(T.c)}">${E(q.no)}</i>`}${tag('tl',k.card)}${tag('tr',k.goal)}${tag('br',k.up)}</div>${label(short(q),T,w)}</div>`}).join('')}).join('');
 let head=t=>{let a=[flag(S.t[t]),`<span>${E(S.t[t].n)}</span>`,`<em>${E(S.t[t].form||'4-3-3')}</em>`];return `<div>${(t?a.reverse():a).join('')}</div>`};
 return `<div class=card><div class=dh>${head(0)}<span style="color:#7ff2d0">LINE-UPS</span>${head(1)}</div><div class=duo><svg viewBox="0 0 100 100" preserveAspectRatio="none" fill="none" stroke="#ffffff66" stroke-width="2"><path vector-effect="non-scaling-stroke" d="M1 2H99V98H1ZM50 2V98M1 22H12V78H1M99 22H88V78H99"/><ellipse vector-effect="non-scaling-stroke" cx="50" cy="50" rx="7" ry="15"/></svg>${players}</div>
 <div class=db>${[0,1].map(t=>`<div><b>SUBS</b> ${S.t[t].p.slice(n).map(q=>`<span><b>${E(q.no)}</b>${E(q.n)} ${marks(t,q.n).dn}</span>`).join('')}<br><b>COACH</b> ${E(S.t[t].coach||'-')}</div>`).join('')}</div></div>`};
const pen=document.createElement('div');pen.id='pen';document.body.appendChild(pen);let penH='';
setInterval(()=>{let P2=S&&S.pen,on=!!(P2&&S.sport=='football'&&S.show&&S.screen=='bar');pen.style.display=on?'block':'none';if(!on)return;
 big.style.display='none';document.getElementById('pop').style.visibility='hidden';fb.style.opacity=1;fb.style.transform='none';
 let len=Math.max(P2.k[0].length,P2.k[1].length),page=Math.max(0,Math.ceil(len/5)-1),sc=t=>P2.k[t].filter(x=>x.g).length;
 let mark=k=>k?`<i class="${k.g?'g':'x'}">${k.g?'✓':'✕'}</i>`:'<i></i>';
 let team=t=>`${flag(S.t[t])}<span class=tn style="border-bottom:6px solid ${E(S.t[t].c)}">${E(S.t[t].n)}</span>`;
 let row=t=>`<div class=pr2>${team(t)}<div class=ks>${Array.from({length:5},(_,i)=>mark(P2.k[t][page*5+i])).join('')}</div><span class=tot>${sc(t)}</span></div>`;
 let body=row(0)+row(1);
 if(P2.all){let h2=Math.min(64,Math.floor(640/Math.max(5,len)));
  let cell=(t,i)=>{let k=P2.k[t][i];return `<div class="hc c${t}">${k?`<span>${E(k.n)}</span><div class=ks>${mark(k)}</div>`:''}</div>`};
  body=`<div class=pr2>${team(0)}<span class=tot>${sc(0)}</span><span class=tot>${sc(1)}</span><span class="tn r" style="border-bottom:6px solid ${E(S.t[1].c)}">${E(S.t[1].n)}</span>${flag(S.t[1])}</div>`+Array.from({length:len},(_,i)=>`<div class=hr style="height:${h2}px;font-size:${Math.min(36,h2-14)}px">${cell(0,i)}<b>${i+1}</b>${cell(1,i)}</div>`).join('')}
 let l=P2.last!=null&&P2.k[P2.last].at(-1);
 let foot=P2.win!=null?`${E(S.t[P2.win].n)} WIN ${sc(P2.win)}-${sc(1-P2.win)} ON PENALTIES`:!P2.all&&l?`${E(l.n)}: ${l.g?'SCORED':l.r=='save'?'SAVED':'MISSED'}`:'';
 let h=`<div class=ph2>PENALTY SHOOTOUT${page&&!P2.all?' · SUDDEN DEATH':''}</div><div class=frame><div style="border-radius:20px;overflow:hidden;background:#08080c">${body}</div></div>${foot?`<div class=pf>${foot}</div>`:''}`;
 if(h!==penH){penH=h;pen.innerHTML=h}},200);

function result(){let f=S.f,P2=S.pen,g=f.g;if(P2&&P2.win!=null)return{t:P2.win,pen:P2.k.map(k=>k.filter(x=>x.g).length)};return g[0]==g[1]?{t:null}:{t:g[0]>g[1]?0:1}}
const full12=full;
full=function(){if(S.sport!='football'||S.screen!='winner')return full12();
 let r=result(),f=S.f,t=r.t,head=E([S.title,S.stage].filter(x=>x).join(' · ')),line=`${E(S.t[0].n)} ${f.g[0]} - ${f.g[1]} ${E(S.t[1].n)}`;
 if(t==null)return `<div class="card win"><div class=wt>${head}</div><div class=wn>DRAW</div><div class=ws>${line}</div></div>`;
 let colors=[S.t[t].c,'#ffd23f','#ffffff','#19e6e6'],conf=Array.from({length:60},(_,i)=>`<i class=cf style="left:${(i*37)%100}%;background:${E(colors[i%4])};animation-delay:-${(i*.53)%4}s"></i>`).join('');
 let scorers=f.ev.filter(e=>e.k=='Goal'&&e.t==t&&e.n).map(e=>E(e.n)+' '+e.m+"'").join(' &nbsp;·&nbsp; ');
 return `<div class="card win">${conf}${S.logo?`<img class=cup src="${E(S.logo)}">`:''}<div class=wt>${head}</div>${S.t[t].logo?`<img class=wf src="${E(S.t[t].logo)}">`:`<span class=wf style="display:block;background:${E(S.t[t].c)}"></span>`}<div class=wn>${E(S.t[t].n)}</div><div class=wt>WINNERS</div><div class=ws>${line}${r.pen?` &nbsp;(PEN ${r.pen[0]}-${r.pen[1]})`:''}</div><div class=wg>${scorers}</div></div>`};

const full13=full;
full=function(){if(S.sport!='football'||S.screen!='winner')return full13();
 let r=result(),t=r.t;if(t==null)return full13();
 let f=S.f,T=S.t[t],head=E([S.title,S.stage].filter(x=>x).join(' · ')),colors=['#19e6e6','#a78bfa','#12c96b',T.c];
 let conf=Array.from({length:70},(_,i)=>`<i class=cf style="left:${(i*41)%100}%;background:${E(colors[i%4])};animation-delay:-${(i*.37)%5}s;animation-duration:${4+i%3}s"></i>`).join('');
 let by=new Map();f.ev.filter(e=>e.k=='Goal'&&e.t==t&&e.n).forEach(e=>by.set(e.n,[...(by.get(e.n)||[]),e.m+"'"]));
 let name=E(T.n),size=Math.min(160,Math.floor(3200/Math.max(1,T.n.length)));
 return `<div class=wx style="--c:${E(T.c)}"><div class=rays></div>${conf}<div class=wtop>${S.logo?`<img src="${E(S.logo)}">`:''}<span>${head}</span></div>
 <div class=wflag>${T.logo?`<img src="${E(T.logo)}">`:`<span style="background:${E(T.c)}"></span>`}<i></i></div>
 <div class=wlab>${S.stage=='Final'?'CHAMPIONS':'WINNERS'}</div><div class=wname style="font-size:${size}px">${name}</div>
 <div class=wres>${flag(S.t[0])}<span>${E(S.t[0].s)}</span><b>${f.g[0]} - ${f.g[1]}</b><span>${E(S.t[1].s)}</span>${flag(S.t[1])}</div>
 ${r.pen?`<div class=wpen>PENALTIES ${r.pen[0]} - ${r.pen[1]}</div>`:''}<div class=wsc>${[...by].map(([n,m])=>`<span>${E(n)} ${m.join(', ')}</span>`).join('')}</div></div>`};
poll()</script>"""

CONTROL = r"""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><style>
body{margin:0;background:#0b1026;color:#fff;font:15px system-ui,Arial}#top{position:sticky;top:0;background:#0b1026;z-index:2}
#pv{position:relative;width:100%;aspect-ratio:16/9;overflow:hidden;background:#1d5c38}iframe{width:1920px;height:1080px;border:0;transform-origin:0 0;position:absolute}
main{padding:10px}button,input,select,textarea{font:600 15px system-ui;border:0;border-radius:10px;padding:12px;box-sizing:border-box}
button{background:#243066;color:#fff}button:active{transform:scale(.96)}.y{background:#ffd23f;color:#111}.red{background:#c92a3f}.green{background:#168a52}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:8px 0}.tabs{display:flex}.tabs button{flex:1;border-radius:0}
input,select,textarea{width:100%;margin:4px 0}h3{margin:16px 0 4px}#info{padding:8px 12px;font-size:18px;font-weight:700}
#sheet{position:fixed;inset:0;background:#0b1026;overflow:auto;padding:14px;z-index:5;display:none}#sheet button{width:100%;margin:4px 0;text-align:left}
</style><style>body{background:#08080c}button{border:2px solid #ffffff14;background:#1b1d2e;min-height:52px}.y{background:#7ff2d0;color:#08080c}.green{background:#12a35a}.red{background:#d32944}
.tabs{gap:6px;padding:0 8px}.tabs button{border-radius:12px}.box{background:#15172a;border-radius:14px;padding:10px;margin:8px 0}
.pr{display:grid;grid-template-columns:54px 1fr 44px 44px 40px;gap:5px;align-items:center;margin:5px 0}.pr input{margin:0;padding:10px 6px}.pr button,.pr label{min-height:42px;padding:0;text-align:center;line-height:40px;border-radius:10px;background:#2a2d48}.pr img{width:42px;height:42px;border-radius:8px}</style><style>.st{display:grid;grid-template-columns:52px 1fr 52px;gap:6px;margin:5px 0;text-align:center;align-items:center}
.ev{display:flex;justify-content:space-between;align-items:center;background:#15172a;border-radius:10px;padding:4px 6px 4px 12px;margin:4px 0}
#sheet button:disabled{opacity:.35}canvas{width:100%;max-width:340px;display:block;margin:auto;background:#333;border-radius:10px}</style><style>#pitch{position:relative;width:100%;aspect-ratio:3/4;border-radius:14px;background:repeating-linear-gradient(#116a3a 0 40px,#157a44 40px 80px);touch-action:none;user-select:none}
#pin{position:absolute;inset:7% 9%}.chip{position:absolute;transform:translate(-50%,-50%);width:64px;text-align:center;font-size:12px;touch-action:none}
.chip b{display:block;width:40px;height:40px;line-height:40px;margin:auto;border-radius:50%;border:2px solid #fff;font-size:16px}
.chip span{display:block;background:#000c;border-radius:5px;white-space:nowrap;overflow:hidden}</style><div id=top><div id=pv><iframe src="/"></iframe></div><div id=info></div><div class=tabs id=tabs></div></div><main id=m></main><div id=sheet></div><script>""" + COMMON + r"""
let S,rev=0,off=0,tab='Match',side=0,hist=[];
const $=id=>document.getElementById(id),now=()=>Date.now()/1000+off;
const inn=()=>({r:0,w:0,b:0,ex:0,bat:{},bowl:{},order:[],s:null,ns:null,bw:null,prev:null,ov:[[]],ovr:[]});
const team=(n,s,c)=>({n,s,c,logo:'',p:Array.from({length:11},(_,i)=>({n:'Player '+(i+1),no:String(i+1),img:''}))});
let match=()=>({f:{g:[0,0],base:0,start:0,period:'1st half',add:0,poss:50,ev:[],st:{Shots:[0,0],'On target':[0,0],Corners:[0,0],Fouls:[0,0],Offsides:[0,0],'Yellow cards':[0,0],'Red cards':[0,0]}},c:{overs:20,inn:0,first:0,i:[inn(),inn()]},pop:null,screen:'bar',show:true});
const fresh=()=>({sport:null,t:[team('Tigers','TIG','#d7263d'),team('Eagles','EAG','#1b6ef3')],...match()});
async function send(){let r=await fetch('/state',{method:'POST',body:JSON.stringify({rev,s:S})});if(r.ok)rev=(await r.json()).rev;else{alert('Onno phone theke change hoyeche, reload hocche');location.reload()}}
function act(fn){let old=JSON.stringify(S);if(fn()===false)return;hist.push(old);if(hist.length>30)hist.shift();render();send()}
function undo(){if(hist.length){S=JSON.parse(hist.pop());render();send()}}
const pop=(a,b,d,c,img)=>S.pop={id:Date.now(),a,b,d,c,img:img||''};
const btn=(label,js,cls='')=>`<button class="${cls}" onclick="${js}">${label}</button>`;
const grid=h=>`<div class=grid>${h}</div>`;
function pick(title,t,filter,cb){sheet.style.display='block';sheet.innerHTML=`<h3>${E(title)}</h3>`+S.t[t].p.map((p,i)=>filter(i)?`<button data-i=${i}>${E(p.no)} &nbsp; ${E(p.n)}</button>`:'').join('')+'<button class=red>Cancel</button>';
 sheet.onclick=e=>{let b=e.target.closest('button');if(!b)return;sheet.style.display='none';if(b.dataset.i!=null)cb(+b.dataset.i)}}
const minute=()=>Math.floor((S.f.base+(S.f.start?now()-S.f.start:0))/60)+1;
function ev_(k){let t=side,f=S.f;pick(k+': '+S.t[t].n,t,()=>1,i=>{
 if(k=='Sub')return pick('Ke namche? (bench)',t,j=>j>=11,j=>act(()=>{let p=S.t[t].p,o=p[i],n=p[j];p[i]=n;p[j]=o;f.ev.push({k,t,n:n.n,m:minute()});pop('SUB',`▲ ${n.no} ${n.n}`,`▼ ${o.no} ${o.n}`,'#168a52',n.img)}));
 act(()=>{let p=P(t,i),m=minute();f.ev.push({k,t,n:p.n,m});
  if(k=='Goal'){f.g[t]++;f.st.Shots[t]++;f.st['On target'][t]++}
  if(k=='Yellow card')f.st['Yellow cards'][t]++;if(k=='Red card')f.st['Red cards'][t]++;if(k=='Offside')f.st.Offsides[t]++;
  pop(k.toUpperCase()+(k=='Goal'?'!':''),`${p.no} ${p.n}`,`${S.t[t].n}  ${m}'`,k=='Yellow card'?'#c99700':k=='Red card'?'#c92a3f':S.t[t].c,p.img)})})}
const stat=(n,d=1)=>act(()=>{S.f.st[n][side]=Math.max(0,S.f.st[n][side]+d)});
function timer(){act(()=>{let f=S.f;if(f.start){f.base+=now()-f.start;f.start=0}else f.start=now()})}
function period(p,min){act(()=>{Object.assign(S.f,{period:p,add:0,start:0});if(min!=null)S.f.base=min*60})}
const bt=()=>S.c.inn?1-S.c.first:S.c.first, I=()=>S.c.i[S.c.inn];
const done=()=>{let i=I(),c=S.c;return i.b>=c.overs*6||i.w>=Math.min((S.n||11),S.t[bt()].p.length)-1||(c.inn&&i.r>c.i[0].r)};
const batter=(i,x)=>{if(!i.bat[x]){i.bat[x]={r:0,b:0,f:0,x:0,out:''};i.order.push(x)}return i.bat[x]};
function choose(k){let i=I(),t=bt();if(k=='bw')pick('Bowler',1-t,x=>x!=i.prev,x=>act(()=>{i=I();i.bw=x;i.bowl[x]??={b:0,r:0,w:0}}));
 else pick(k=='s'?'Striker':'Non-striker',t,x=>x!=i.s&&x!=i.ns&&!i.bat[x]?.out,x=>act(()=>{i=I();i[k]=x;batter(i,x)}))}
function ball(type,n,how,who){act(()=>{let i=I(),c=S.c,t=bt();if(done()){alert('Innings sesh');return false}
 if(i.s==null||i.ns==null||i.bw==null){alert('Age striker, non-striker ar bowler select korun');return false}
 let st=i.s,b=batter(i,st),w=i.bowl[i.bw],legal=type!='Wd'&&type!='Nb',extra=type=='Wd'?1+n:type=='Nb'?1:type=='B'||type=='Lb'?n:0,off_=type==''||type=='Nb'?n:0;
 i.r+=off_+extra;i.ex+=extra;b.r+=off_;if(type!='Wd')b.b++;if(off_==4)b.f++;if(off_==6)b.x++;
 w.r+=off_+(type=='Wd'||type=='Nb'?extra:0);if(legal){i.b++;w.b++}
 let label=type?type+(n?'+'+n:''):String(n);
 if(n%2)[i.s,i.ns]=[i.ns,i.s];
 if(how){let out=who=='ns'?(n%2?i.s:i.ns):(n%2?i.ns:i.s);i.w++;label='W'+(n?'+'+n:'');i.bat[out].out=how=='Run out'?how:how+' b '+P(1-t,i.bw).n;if(how!='Run out')w.w++;
  pop('OUT!',P(t,out).n+`  ${i.bat[out].r} (${i.bat[out].b})`,i.bat[out].out,'#c92a3f',P(t,out).img);i.s==out?i.s=null:i.ns=null}
 else if(off_==4||off_==6)pop(off_==4?'FOUR':'SIX',P(t,st).n,`${b.r} (${b.b})`,off_==4?'#1677c9':'#7b35c9',P(t,st).img);
 i.ov[i.ov.length-1].push(label);let o=i.ov.length-1;i.ovr[o]=(i.ovr[o]||0)+off_+extra;
 if(legal&&i.b%6==0){[i.s,i.ns]=[i.ns,i.s];i.prev=i.bw;i.bw=null;i.ov.push([])}})}
const runs=n=>ball($('type').value,n);
function wicket(){let h=$('how').value,n=h=='Run out'?+($('ro').value):0;ball('',n,h,h=='Run out'&&confirm('Non-striker out? (Cancel = striker)')?'ns':'s')}
let show_=k=>act(()=>{S.screen=k;S.show=true});
function photo(file,size,cb){let im=new Image();im.onload=()=>{let c=document.createElement('canvas'),m=Math.min(im.width,im.height);c.width=c.height=size;c.getContext('2d').drawImage(im,(im.width-m)/2,(im.height-m)/2,m,m,0,0,size,size);cb(c.toDataURL('image/png'))};im.src=URL.createObjectURL(file)}
let upload=(el,t,i)=>photo(el.files[0],140,d=>act(()=>{i<0?S.t[t].logo=d:S.t[t].p[i].img=d}));
function saveTeam(t){act(()=>{let T=S.t[t];T.n=$('n'+t).value;T.s=$('s'+t).value;T.c=$('c'+t).value;
 T.p=$('p'+t).value.split('\n').map(x=>x.trim()).filter(x=>x).map((x,i)=>{let a=x.match(/^(\d+)\s+(.+)/),n=a?a[2]:x;return{no:a?a[1]:String(i+1),n,img:T.p.find(p=>p.n==n)?.img||''}})});alert('Saved')}
function render(){if(!S.sport){tabs.innerHTML='';info.textContent='Kon khela?';m.innerHTML=grid(btn('⚽ Football',"act(()=>{S.sport='football'})",'y')+btn('🏏 Cricket',"act(()=>{S.sport='cricket'})",'y'));return}
 let fb=S.sport=='football';tabs.innerHTML=['Match','Teams','Screen'].map(x=>btn(x,`tab='${x}';render()`,x==tab?'y':'')).join('');
 let h='';
 if(tab=='Teams')h=[0,1].map(t=>{let T=S.t[t];return `<h3>Team ${t+1}</h3><input id=n${t} value="${E(T.n)}"><input id=s${t} value="${E(T.s)}" maxlength=4><input type=color id=c${t} value="${E(T.c)}">
 Protiti line e: jersey number, tarpor naam. Prothom 11 jon line-up.<textarea id=p${t} rows=14>${E(T.p.map(p=>p.no+' '+p.n).join('\n'))}</textarea>${btn('Save team',`saveTeam(${t})`,'green')}
 <h3>Logo</h3><input type=file accept=image/* onchange="upload(this,${t},-1)"><details><summary>Player photos</summary>${T.p.map((p,i)=>`<p>${p.img?'✅':''} ${E(p.n)}<input type=file accept=image/* onchange="upload(this,${t},${i})">`).join('')}</details>`}).join('');
 if(tab=='Screen')h='<h3>Screen e ki dekhabe</h3>'+grid([['bar','Score bar'],['lineup','Line-ups'],...(fb?[['stats','Match stats']]:[['card','Batting card'],['bowling','Bowling card'],['overs','Run per over'],['target','Target']])].map(([k,l])=>btn(l,`show_('${k}')`,S.screen==k?'y':'')).join('')+btn(S.show?'Hide all':'Show',"act(()=>{S.show=!S.show})",'red'))+'<h3>Match</h3>'+grid(btn('New match',"confirm('Score reset? Team thakbe')&&act(()=>{Object.assign(S,match())})",'red')+btn('Change sport',"act(()=>{S.sport=null;S.screen='bar'})"));
 if(tab=='Match'&&fb){let f=S.f;h=grid([0,1].map(t=>btn(E(S.t[t].n),`side=${t};render()`,side==t?'y':'')).join(''))
  +grid(['Goal','Yellow card','Red card','Sub','Offside','Injury'].map(k=>btn(k,`ev_('${k}')`,k=='Goal'?'green':'')).join(''))
  +'<h3>Stats (+1)</h3>'+grid(['Shots','On target','Corners','Fouls'].map(n=>btn(`${n} ${f.st[n][side]}`,`stat('${n}')`)).join(''))
  +`Possession: ${E(S.t[0].s)} ${f.poss}%<input type=range min=0 max=100 value=${f.poss} onchange="act(()=>{S.f.poss=+this.value})"><h3>Clock</h3>`
  +grid(btn(f.start?'Pause':'Start','timer()','green')+btn('1st half',"period('1st half',0)")+btn('Half time',"period('HT')")+btn('2nd half',"period('2nd half',45)")+btn('Full time',"period('FT')")+btn('Added time',"act(()=>{S.f.add=+prompt('Koto minute?')||0})")+btn('Set minute',"let v=prompt('Minute?');v&&act(()=>{S.f.base=+v*60;S.f.start&&(S.f.start=now())})")+btn('Goal -1',"act(()=>{S.f.g[side]=Math.max(0,S.f.g[side]-1);let k=S.f.ev.findLastIndex(e=>e.k=='Goal'&&e.t==side);k>=0&&S.f.ev.splice(k,1)})",'red'))}
 if(tab=='Match'&&!fb){let c=S.c,i=I(),t=bt(),nm=(x,k)=>x==null?'Select':E(P(k,x).n);
  h=grid(btn('Striker<br>'+nm(i.s,t),"choose('s')",i.s==null?'red':'')+btn('Non-striker<br>'+nm(i.ns,t),"choose('ns')",i.ns==null?'red':'')+btn('Bowler<br>'+nm(i.bw,1-t),"choose('bw')",i.bw==null?'red':''))
  +`<select id=type><option value="">Normal ball</option><option value=Wd>Wide</option><option value=Nb>No ball</option><option value=B>Bye</option><option value=Lb>Leg bye</option></select>`
  +grid([0,1,2,3,4,6].map(n=>btn(n,`runs(${n})`,n>3?'y':'')).join(''))
  +`<h3>Wicket</h3><select id=how><option>Bowled<option>Caught<option>LBW<option>Stumped<option>Run out<option>Hit wicket</select><select id=ro><option value=0>Run out: 0 run<option value=1>1 run<option value=2>2 run</select>`
  +grid(btn('OUT','wicket()','red')+btn('Swap strike',"act(()=>{let i=I();[i.s,i.ns]=[i.ns,i.s]})")+btn(c.inn?'2nd innings':'End innings',"!S.c.inn&&confirm('Start 2nd innings?')&&act(()=>{S.c.inn=1;S.screen='target'})"))
  +`<h3>Setup</h3>Overs<input type=number value=${c.overs} onchange="act(()=>{S.c.overs=+this.value||20})">Age batting<select onchange="act(()=>{S.c.first=+this.value})" ${i.b||c.inn?'disabled':''}>${[0,1].map(x=>`<option value=${x} ${c.first==x?'selected':''}>${E(S.t[x].n)}</option>`).join('')}</select>`}
 m.innerHTML=h+grid(btn('↶ Undo','undo()','red'));head()}
function head(){if(!S.sport)return;let f=S.f,i=I();info.textContent=(S.sport=='football'?`${S.t[0].s} ${f.g[0]}-${f.g[1]} ${S.t[1].s} | ${clock(f,now())} ${f.period}`:`${S.t[bt()].s} ${i.r}/${i.w} (${ovs(i.b)})${done()?' | innings sesh':''}`)+' | '+(S.show?S.screen:'hidden')}
const fit=()=>document.querySelector('iframe').style.transform=`scale(${pv.clientWidth/1920})`;onresize=fit;
(async()=>{let d=await(await fetch('/state')).json();rev=d.rev;off=d.now-Date.now()/1000;S=d.s||fresh();render();fit();setInterval(head,500)})();
let chain=Promise.resolve();const rawSend=send;send=()=>chain=chain.then(rawSend);
const num=()=>S.n||11;
let quiet=fn=>{fn();send()};
function ask(title,opts,cb){sheet.style.display='block';sheet.innerHTML=`<h3>${E(title)}</h3>`+opts.map((o,i)=>`<button data-i=${i}>${E(o)}</button>`).join('')+'<button class=red>Cancel</button>';
 sheet.onclick=e=>{let b=e.target.closest('button');if(!b)return;sheet.style.display='none';if(b.dataset.i!=null)cb(opts[b.dataset.i],+b.dataset.i)}}
const maxO=()=>Math.ceil(S.c.overs/5);
choose=function(k){let i=I(),t=bt();
 if(k=='bw'){if(i.bw!=null&&i.b%6)if(!confirm('Over sesh hoyni. Injury hole tobei bowler bodlan. Bodlaben?'))return;
  pick('Bowler (max '+maxO()+' over)',1-t,x=>x<num()&&x!=i.prev&&(i.bowl[x]?.b||0)<maxO()*6,x=>act(()=>{i=I();i.bw=x;i.bowl[x]??={b:0,r:0,w:0}}))}
 else pick(k=='s'?'Striker':'Non-striker',t,x=>x<num()&&x!=i.s&&x!=i.ns&&!i.bat[x]?.out,x=>act(()=>{i=I();i[k]=x;batter(i,x)}))};
const rawBall=ball;
ball=function(type,n,how,who,fielder){let before=JSON.stringify(S),i=I();
 if(S.free&&how&&how!='Run out'){alert('Free hit e shudhu Run out hote pare');return}
 rawBall(type,n,how,who);if(JSON.stringify(S)==before)return;i=I();
 if(fielder){let B=JSON.parse(before).c.i[S.c.inn].bat,o=i.bat[i.order.find(x=>i.bat[x].out&&!B[x]?.out)];if(o)o.out=how=='Caught'?'c '+fielder+' '+o.out.slice(7):how=='Stumped'?'st '+fielder+' '+o.out.slice(8):'Run out ('+fielder+')';S.pop.d=o.out}
 S.free=type=='Nb'||(S.free&&type=='Wd');$('type')&&($('type').value='');send();render();
 if(done())return;if(i.s==null)choose('s');else if(i.ns==null)choose('ns');else if(i.bw==null)choose('bw')};
wicket=function(){let type=$('type').value,i=I();if(i.s==null||i.ns==null||i.bw==null){alert('Age striker, non-striker, bowler select korun');return}
 let list=S.free?['Run out']:type=='Wd'?['Run out','Stumped','Hit wicket']:type?['Run out']:['Bowled','Caught','LBW','Run out','Stumped','Hit wicket'];
 ask('Kivabe out?',list,how=>{let field=cb=>ask('Fielder / keeper ke?',S.t[1-bt()].p.slice(0,num()).map(p=>p.n),cb);
  if(how=='Run out')ask('Ke out?',[P(bt(),i.s).n,P(bt(),i.ns).n],(_,w)=>ask('Koto run complete hoyechilo?',[0,1,2,3],(r)=>field(f=>ball(type,r,how,w?'ns':'s',f))));
  else if(how=='Caught'||how=='Stumped')field(f=>ball(type,0,how,'s',f));else ball(type,0,how,'s')})};
function setP(t,i,k,v){quiet(()=>{let T=S.t[t];if(k=='n'&&T.cap==T.p[i].n)T.cap=v;T.p[i][k]=v})}
function size(t,d){act(()=>{let p=S.t[t].p;if(d>0)p.push({n:'Player '+(p.length+1),no:String(p.length+1),img:''});else if(p.length>2&&!S.c.i.some(x=>x.order.length)&&!S.f.ev.length)p.pop();else{alert('Match cholakalin player remove kora jabe na');return false}})}
function teams(){return `<div class=box>Protiti dole koto jon khelbe<input type=number min=2 max=15 value=${num()} onchange="act(()=>{S.n=Math.max(2,Math.min(15,+this.value||11))})">Tournament<input value="${E(S.title||'')}" onchange="quiet(()=>S.title=this.value)">Venue<input value="${E(S.venue||'')}" onchange="quiet(()=>S.venue=this.value)"></div>`+
 [0,1].map(t=>{let T=S.t[t],f=(k,l,v)=>`${l}<input value="${E(v)}" onchange="quiet(()=>S.t[${t}].${k}=this.value)">`;
 return `<div class=box><h3>Team ${t+1}</h3>${f('n','Naam',T.n)}${f('s','Short naam',T.s)}${f('coach','Coach',T.coach||'')}${S.sport=='football'?f('form','Formation (4-3-3)',T.form||'4-3-3'):''}Color<input type=color value="${E(T.c)}" onchange="quiet(()=>S.t[${t}].c=this.value)">Flag / logo<input type=file accept=image/* onchange="upload(this,${t},-1)"><h3>Players: jersey, naam, photo, captain</h3>`+
 T.p.map((p,i)=>`${i==num()?'<h3>Substitutes</h3>':''}<div class=pr><input inputmode=numeric value="${E(p.no)}" onchange="setP(${t},${i},'no',this.value)"><input value="${E(p.n)}" onchange="setP(${t},${i},'n',this.value)"><label>${p.img?`<img src="${p.img}">`:'📷'}<input type=file accept=image/* hidden onchange="upload(this,${t},${i})"></label><button class="${T.cap==p.n?'y':''}" onclick="act(()=>{S.t[${t}].cap=S.t[${t}].p[${i}].n})">C</button><span></span></div>`).join('')+
 btn('+ Player',`size(${t},1)`,'green')+' '+btn('− Last player',`size(${t},-1)`,'red')+'</div>'}).join('')}
const rawRender=render;
render=function(){rawRender();if(!S.sport)return;
 if(tab=='Teams')m.innerHTML=teams();
 if(tab=='Screen')m.insertAdjacentHTML('afterbegin','<h3>Broadcast screen</h3>'+grid([['intro','Match intro'],['lu0',E(S.t[0].s)+' line-up'],['lu1',E(S.t[1].s)+' line-up']].map(([k,l])=>btn(l,`show_('${k}')`,S.screen==k?'y':'')).join('')+(S.sport=='football'?btn('Bar: '+(S.pos=='top'?'upore':'niche'),"act(()=>{S.pos=S.pos=='top'?'':'top'})"):'')));
 if(tab=='Match'&&S.sport=='football')m.insertAdjacentHTML('beforeend','<h3>Added time</h3>'+grid([0,1,2,3,4,5,6,8,10].map(n=>btn(n?'+'+n:'Off',`act(()=>{S.f.add=${n}})`,S.f.add==n?'y':'')).join('')));
 if(tab=='Match'&&S.sport=='cricket'){$('how').previousElementSibling.remove();$('how').style.display=$('ro').style.display='none';if(S.free)m.insertAdjacentHTML('afterbegin','<div class="box y">FREE HIT</div>')}};

const KEY={Goal:['Shots','On target'],'Yellow card':['Yellow cards'],'Red card':['Red cards'],Offside:['Offsides']};
const bump=(n,t,d)=>S.f.st[n][t]=Math.max(0,S.f.st[n][t]+d);
quiet=fn=>{fn();hist.length=0;send()};
show_=k=>{S.screen=k;S.show=true;render();send()};
const sentOff=(t,n)=>S.f.ev.some(e=>e.k=='Red card'&&e.t==t&&e.n==n);
function listP(title,t,f,cb){let off=S.t[t].off||[];
 let row=(p,i)=>{let why=sentOff(t,p.n)?'red card':off.includes(p.n)?'sub hoye geche':'';return `<button data-i=${i} ${why?'disabled':''}>${E(p.no)} &nbsp; ${E(p.n)} ${why?'('+why+')':''}</button>`};
 let part=(h,ok)=>{let x=S.t[t].p.map((p,i)=>ok(i)&&f(i)?row(p,i):'').join('');return x?`<h3>${h}</h3>`+x:''};
 sheet.style.display='block';sheet.scrollTop=0;sheet.innerHTML=`<h3>${E(title)}</h3>`+part('Mathe (playing)',i=>i<num())+part('Substitutes',i=>i>=num())+'<button class=red>Cancel</button>';
 sheet.onclick=e=>{let b=e.target.closest('button');if(!b)return;sheet.style.display='none';if(b.dataset.i!=null)cb(+b.dataset.i)}}
ev_=function(k){let t=side,T=S.t[t],m=minute();
 if(k=='Sub')return listP('Ke namche?',t,i=>i<num(),i=>listP('Ke uthche?',t,j=>j>=num(),j=>act(()=>{let q=S.t[t],o=q.p[i],n=q.p[j];q.p[i]=n;q.p[j]=o;(q.off??=[]).push(o.n);S.f.ev.push({k,t,n:n.n,out:o.n,m});pop('SUB',`▲ ${n.no} ${n.n}`,`▼ ${o.no} ${o.n}`,'#168a52',n.img)})));
 listP(k+': '+T.n,t,i=>k=='Yellow card'||k=='Red card'||i<num(),i=>act(()=>{let p=P(t,i),f=S.f;
  let add=(kind,auto)=>{f.ev.push({k:kind,t,n:p.n,m,auto});(KEY[kind]||[]).forEach(x=>bump(x,t,1))};
  let second=k=='Yellow card'&&f.ev.some(e=>e.k==k&&e.t==t&&e.n==p.n);
  if(k=='Goal')f.g[t]++;add(k);if(second)add('Red card',true);
  pop(second?'2ND YELLOW = RED':k=='Goal'?'GOAL!':k.toUpperCase(),`${p.no} ${p.n}`,`${S.t[t].n}  ${m}'`,second||k=='Red card'?'#c92a3f':k=='Yellow card'?'#c99700':S.t[t].c,p.img)}))};
function drop(x){act(()=>{let f=S.f,e=f.ev[x];
 if(e.k=='Sub'){let q=S.t[e.t],a=q.p.findIndex(p=>p.n==e.n),b=q.p.findIndex(p=>p.n==e.out);if(a<0||b<0||a>=num()){alert('Ei player abar bodol hoyeche, age porer sub ta remove korun');return false}[q.p[a],q.p[b]]=[q.p[b],q.p[a]];q.off=q.off.filter(n=>n!=e.out)}
 (KEY[e.k]||[]).forEach(k=>bump(k,e.t,-1));if(e.k=='Goal'){f.g[e.t]=Math.max(0,f.g[e.t]-1);if(confirm('Screen e "GOAL DISALLOWED" dekhaben?'))pop('NO GOAL',e.n||S.t[e.t].n,'Goal disallowed','#c92a3f')}
 f.ev.splice(x,1);if(e.k=='Yellow card'){let r=f.ev.findIndex(v=>v.auto&&v.t==e.t&&v.n==e.n);if(r>=0){f.ev.splice(r,1);bump('Red cards',e.t,-1)}}})}
function score(t,d){if(d>0)return act(()=>{S.f.g[t]++;S.f.ev.push({k:'Goal',t,n:'',m:minute()});KEY.Goal.forEach(k=>bump(k,t,1))});
 let x=S.f.ev.map(e=>e.k=='Goal'&&e.t==t).lastIndexOf(true);x>=0?drop(x):act(()=>{S.f.g[t]=Math.max(0,S.f.g[t]-1)})}
function fmatch(){let f=S.f,row=(label,minus,plus)=>`<div class=st>${btn('−',minus,'red')}<b>${label}</b>${btn('+',plus,'green')}</div>`;
 return '<h3>Score</h3>'+[0,1].map(t=>row(`${E(S.t[t].n)}: ${f.g[t]}`,`score(${t},-1)`,`score(${t},1)`)).join('')
 +'<h3>Event (team beche nin)</h3>'+grid([0,1].map(t=>btn(E(S.t[t].n),`side=${t};render()`,side==t?'y':'')).join(''))
 +grid(['Goal','Yellow card','Red card','Sub','Offside','Injury'].map(k=>btn(k,`ev_('${k}')`,k=='Goal'?'green':'')).join(''))
 +`<h3>Stats: ${E(S.t[side].n)}</h3>`+['Shots','On target','Corners','Fouls','Offsides'].map(n=>row(`${n}: ${f.st[n][side]}`,`stat('${n}',-1)`,`stat('${n}',1)`)).join('')
 +`Possession ${E(S.t[0].s)} ${f.poss}%<input type=range min=0 max=100 value=${f.poss} onchange="act(()=>{S.f.poss=+this.value})"><h3>Clock</h3>`
 +grid(btn(f.start?'Pause':'Start','timer()','green')+btn('1st half',"period('1st half',0)")+btn('Half time',"period('HT')")+btn('2nd half',"period('2nd half',45)")+btn('Full time',"period('FT')")+btn('Set minute',"let v=prompt('Minute?');v&&act(()=>{S.f.base=+v*60;S.f.start&&(S.f.start=now())})"))
 +'<h3>Added time</h3>'+grid([0,1,2,3,4,5,6,8,10].map(n=>btn(n?'+'+n:'Off',`act(()=>{S.f.add=${n}})`,f.add==n?'y':'')).join(''))
 +grid(btn(S.big?'Niche boro score: ON':'Niche boro score: OFF','big_()',S.big?'y':''))
 +'<h3>Match log (✕ = shudhu eta remove)</h3>'+f.ev.map((e,x)=>`<div class=ev><span>${e.m}' ${E(e.k)}: ${E(e.n||S.t[e.t].s)}${e.out?' ⇄ '+E(e.out):''}</span>${btn('✕',`drop(${x})`,'red')}</div>`).reverse().join('')
 +grid(btn('↶ Undo last','undo()','red'))}
function big_(){S.big=!S.big;render();send()}
function crop(file,w,h,cb){let im=new Image();im.onload=()=>{sheet.style.display='block';sheet.onclick=null;
 sheet.innerHTML=`<h3>Crop: slider diye boshan</h3><canvas width=${w} height=${h}></canvas>Zoom<input type=range id=cz min=50 max=400>Dane-bame<input type=range id=cx min=-100 max=100 value=0>Upore-niche<input type=range id=cy min=-100 max=100 value=0><button class=green id=ok>OK</button><button class=red id=no>Cancel</button>`;
 let c=sheet.querySelector('canvas'),g=c.getContext('2d'),fit=Math.min(w/im.width,h/im.height);$('cz').value=Math.max(w/im.width,h/im.height)/fit*100;
 let paint=()=>{let z=fit*$('cz').value/100,iw=im.width*z,ih=im.height*z;g.clearRect(0,0,w,h);g.drawImage(im,(w-iw)/2+$('cx').value/100*Math.max(w,iw)/2,(h-ih)/2+$('cy').value/100*Math.max(h,ih)/2,iw,ih)};
 ['cz','cx','cy'].forEach(i=>$(i).oninput=paint);paint();$('ok').onclick=()=>{sheet.style.display='none';cb(c.toDataURL('image/png'))};$('no').onclick=()=>sheet.style.display='none'};im.src=URL.createObjectURL(file)}
upload=(el,t,i)=>{if(!el.files[0])return;crop(el.files[0],t>=0&&i<0?240:180,t>=0&&i<0?160:180,d=>act(()=>{t<0?S.logo=d:i<0?S.t[t].logo=d:S.t[t].p[i].img=d}));el.value=''};
const prevRender=render;
render=function(){prevRender();if(!S.sport)return;
 if(tab=='Match'&&S.sport=='football'){m.innerHTML=fmatch();head()}
 if(tab=='Teams')m.insertAdjacentHTML('afterbegin',`<div class=box>Tournament logo (score bar er majhe)<input type=file accept=image/* onchange="upload(this,-1,-1)"></div>`);
 if(tab=='Screen')[...m.querySelectorAll('button')].find(b=>b.textContent.startsWith('Bar:'))?.remove()};
const oldMatch=match;match=()=>{S?.t.forEach(T=>T.off=[]);return oldMatch()};

score=(t,d)=>{if(d>0){side=t;render();return ev_('Goal')}
 let x=S.f.ev.map(e=>e.k=='Goal'&&e.t==t).lastIndexOf(true);x>=0?drop(x):act(()=>{S.f.g[t]=Math.max(0,S.f.g[t]-1)})};
function who(x){let e=S.f.ev[x];listP('Goal ke korlo?',e.t,i=>i<num(),i=>act(()=>{let p=P(e.t,i);S.f.ev[x].n=p.n}))}
const prevR=render;
render=function(){prevR();if(S.sport=='football'&&tab=='Match'){
 let goals=S.f.ev.map((e,x)=>[e,x]).filter(([e])=>e.k=='Goal');
 m.insertAdjacentHTML('afterbegin',goals.filter(([e])=>!e.n).map(([e,x])=>btn(`${e.m}' ${E(S.t[e.t].s)} goal: scorer select korun`,`who(${x})`,'y')).join(''))}};
upload=(el,t,i)=>{if(!el.files[0])return;let flagShape=t>=0&&i<0;
 crop(el.files[0],flagShape?240:180,flagShape?160:180,d=>act(()=>{t<0?S.logo=d:i<0?S.t[t].logo=d:S.t[t].p[i].img=d}));el.value=''};
const prevCrop=crop;
crop=(file,w,h,cb)=>{prevCrop(file,w,h,cb);let wait=setInterval(()=>{let z=$('cz');if(!z||!sheet.querySelector('canvas'))return;clearInterval(wait);
 let cover=z.value;z.min=10;z.max=Math.max(400,cover*3);z.value=cover;
 let set=v=>{z.value=v;$('cx').value=$('cy').value=0;z.oninput()};
 let a=document.createElement('button'),b=document.createElement('button');a.textContent='Box bhore din';b.textContent='Puro chobi dekhan';a.onclick=()=>set(cover);b.onclick=()=>set(100);$('ok').before(a,b)},50)};

const render4=render;
render=function(){render4();if(S.sport&&tab=='Teams')m.insertAdjacentHTML('afterbegin',`<div class=box>Match er dhoron<select onchange="quiet(()=>S.stage=this.value)">${['','Friendly','Group stage','Round of 16','Quarter final','Semi final','Third place','Final'].map(x=>`<option value="${x}" ${(S.stage||'')==x?'selected':''}>${x||'Kichu na'}</option>`).join('')}</select></div>`)};

const FORMS=['4-3-3','4-4-2','4-2-3-1','3-5-2','5-3-2','4-1-4-1','3-4-3','5-4-1'];
function setForm(t,f){act(()=>{S.t[t].form=f;S.t[t].pos=null})}
function editor(){let t=side,T=S.t[t],xi=T.p.slice(0,num()),pos=spots(T,xi.length);
 return grid([0,1].map(i=>btn(E(S.t[i].n),`side=${i};render()`,t==i?'y':'')).join(''))+'<h3>Formation</h3>'+grid(FORMS.map(f=>btn(f,`setForm(${t},'${f}')`,(T.form||'4-3-3')==f?'y':'')).join(''))
 +`Nijer formation (jemon 4-1-3-2)<input value="${E(T.form||'4-3-3')}" onchange="setForm(${t},this.value)"><p>Player ke <b>tene</b> jekhane iccha rakhun. Onno player er upore charle jayga bodol hobe. <b>Tap</b> korle bench theke player bodlano jay.</p>
 <div id=pitch><div id=pin>${xi.map((p,i)=>`<div class=chip data-i=${i} style="left:${pos[i][0]}%;top:${100-pos[i][1]}%"><b style="background:${E(T.c)}">${E(p.no)}</b><span>${E(p.n)}</span></div>`).join('')}</div></div>`
 +grid(btn('Screen e dekhao',`show_('lu${t}')`,'green')+btn('Position reset',`setForm(${t},S.t[${t}].form||'4-3-3')`,'red'))}
function drag(){let box=$('pin');if(!box)return;box.querySelectorAll('.chip').forEach(c=>c.onpointerdown=e=>{e.preventDefault();c.setPointerCapture(e.pointerId);
 let t=side,i=+c.dataset.i,x0=e.clientX,y0=e.clientY,moved=false,at;
 c.onpointermove=v=>{if(Math.hypot(v.clientX-x0,v.clientY-y0)<8&&!moved)return;moved=true;let r=box.getBoundingClientRect(),cl=a=>Math.round(Math.max(0,Math.min(100,a)));
  at=[cl((v.clientX-r.left)/r.width*100),cl(100-(v.clientY-r.top)/r.height*100)];c.style.left=at[0]+'%';c.style.top=100-at[1]+'%'};
 c.onpointercancel=()=>render();
 c.onpointerup=()=>{c.onpointermove=null;if(!moved)return listP(S.t[t].p[i].n+' er jaygay ke? (sub na)',t,j=>j>=num(),j=>act(()=>{let p=S.t[t].p;[p[i],p[j]]=[p[j],p[i]]}));
  act(()=>{let T=S.t[t],pos=spots(T,Math.min(num(),T.p.length)),o=pos.findIndex((a,j)=>j!=i&&Math.hypot(a[0]-at[0],a[1]-at[1])<8);
   if(o>=0)[pos[i],pos[o]]=[pos[o],pos[i]];else pos[i]=at;T.pos=pos;T.posForm=T.form||'4-3-3'})}})}
const render6=render;
render=function(){render6();if(!S.sport||S.sport!='football')return;
 tabs.insertAdjacentHTML('beforeend',btn('Line-up',"tab='Lineup';render()",tab=='Lineup'?'y':''));
 if(tab=='Lineup'){m.innerHTML=editor();drag()}};

const match7=match;match=()=>({...match7(),pen:null});
const turn=()=>{let k=S.pen.k,f=S.pen.first;return k[f].length<=k[1-f].length?f:1-f};
function winner(k){let g=k.map(a=>a.filter(x=>x.g).length),n=k.map(a=>a.length);
 for(let t of [0,1]){let o=1-t;if(n[0]<=5&&n[1]<=5){if(g[t]>g[o]+(5-n[o]))return t}else if(n[0]==n[1]&&g[t]>g[o])return t}return null}
function penStart(first){act(()=>{S.pen={first,k:[[],[]],last:null,win:null};S.f.period='PENALTIES';S.f.start=0;S.screen='bar';S.show=true})}
function kick(g){let t=turn(),all=S.t[t].p.map((p,i)=>i).filter(i=>i<num()&&!sentOff(t,S.t[t].p[i].n)),taken=S.pen.k[t].map(x=>x.n);
 let round=Math.floor(taken.length/Math.max(1,all.length)),count=n=>taken.filter(x=>x==n).length;
 listP(S.t[t].n+': ke kick nilo?',t,i=>all.includes(i)&&count(S.t[t].p[i].n)<=round,i=>act(()=>{let K=S.t[1-t].p.slice(0,num()),ps=spots(S.t[1-t],K.length),gk=K[ps.reduce((a,v,j)=>v[1]<ps[a][1]?j:a,0)];S.pen.k[t].push({n:S.t[t].p[i].n,r:g,g:g=='goal',gk:gk?gk.n:''});S.pen.last=t;S.pen.win=winner(S.pen.k)}))}
function penUndo(){act(()=>{let P2=S.pen;if(P2.last==null)return false;let t=P2.k[0].length+P2.k[1].length;let lastT=(t-1)%2?1-P2.first:P2.first;P2.k[lastT].pop();P2.last=t>1?1-lastT:null;P2.win=winner(P2.k)})}
function penBox(){let P2=S.pen;if(!P2)return '<h3>Penalty shootout</h3>Ke age kick nibe?'+grid([0,1].map(t=>btn(E(S.t[t].n),`penStart(${t})`,'y')).join(''));
 let sc=t=>P2.k[t].map(x=>x.g?'✅':'❌').join('')+' '+P2.k[t].filter(x=>x.g).length;
 return `<div class=box><h3>Penalty shootout</h3>${[0,1].map(t=>`<p><b>${E(S.t[t].s)}</b> ${sc(t)}</p>`).join('')}${P2.win!=null?`<h3>${E(S.t[P2.win].n)} joyi</h3>`:`<p>Ekhon kick: <b>${E(S.t[turn()].n)}</b></p>`+grid(btn('⚽ GOAL',"kick('goal')",'green')+btn('🧤 SAVE',"kick('save')",'red')+btn('✕ MISS',"kick('miss')",'red'))}
 ${grid(btn(P2.all?'Sob kick: ON':'Sob kick dekhao','act(()=>{S.pen.all=!S.pen.all})',P2.all?'y':'')+btn('Last kick muchun','penUndo()')+btn('Shootout bondho',"confirm('Shootout muche jabe. Bondho?')&&act(()=>{S.pen=null;S.f.period='AET'})",'red'))}</div>`}
const render7=render;
render=function(){render7();if(S.sport!='football'||tab!='Match')return;
 m.insertAdjacentHTML(S.pen?'afterbegin':'beforeend',penBox());
 let h=[...m.querySelectorAll('h3')].find(x=>x.textContent=='Added time');
 if(h)h.insertAdjacentHTML('beforebegin','<h3>Extra time</h3>'+grid(btn('Extra 1st half',"period('ET 1st',90)")+btn('Extra half time',"period('ET HT')")+btn('Extra 2nd half',"period('ET 2nd',105)")+btn('Extra time sesh',"period('AET')")))};

period=(p,min)=>{let f=S.f,cur=f.base+(f.start?now()-f.start:0);
 if(min!=null&&cur>min*60+60&&!confirm('Clock '+min+':00 e fire jabe. Thik ache?'))return;
 act(()=>{let f=S.f;f.base=min!=null?min*60:f.base+(f.start?now()-f.start:0);f.start=0;f.period=p;f.add=0})};
const render8=render;
render=function(){render8();if(S.sport!='football'||tab!='Match')return;
 let hs=[...m.querySelectorAll('h3')],find=t=>hs.find(x=>x.textContent==t),ck=find('Clock'),ex=find('Extra time'),ad=find('Added time');
 [ex,ck].forEach(h=>{if(h){h.nextElementSibling.remove();h.remove()}});
 let f=S.f,b=(label,hint,p,min)=>btn(`${label}<br><small>${hint}</small>`,`period('${p}'${min!=null?','+min:''})`,f.period==p?'y':'');
 ad.insertAdjacentHTML('beforebegin',`<h3>Clock</h3><div class=box>Screen e ekhon: <b>${PN[f.period]||f.period}</b><br>1) Period beche nin. 2) Khela shuru hole <b>Start</b> chapun.</div>`
 +grid(btn(f.start?'⏸ Pause':'▶ Start','timer()',f.start?'red':'green')+btn('Set minute<br><small>time thik korte</small>',"let v=prompt('Minute?');v&&act(()=>{S.f.base=+v*60;S.f.start&&(S.f.start=now())})"))
 +grid(b('1st half','00:00','1st half',0)+b('Half time','HT','HT')+b('2nd half','45:00','2nd half',45)+b('Full time','FT','FT')+b('Extra 1st','90:00','ET 1st',90)+b('Extra break','ET HT','ET HT')+b('Extra 2nd','105:00','ET 2nd',105)+b('Extra sesh','AET','AET')))};

const render9=render;
render=function(){render9();if(S.sport!='football'||tab!='Match')return;
 let h=[...m.querySelectorAll('h3')].find(x=>x.textContent=='Added time'),end={'1st half':'45:00','2nd half':'90:00','ET 1st':'105:00','ET 2nd':'120:00'}[S.f.period];
 if(h)h.insertAdjacentHTML('afterend',`<div class=box>${end?`Ekhon <b>${PN[S.f.period]}</b>: clock <b>${end}</b> e theme, tarpor extra time alada gonbe.`:'Khela cholche na, tai added time dorkar nei.'}<br>90 minute er added time er jonno <b>2nd half</b> ei thakun. <b>Extra 1st</b> shudhu draw hole.</div>`)};

const render12=render;
render=function(){render12();if(S.sport!='football')return;
 let win=S.pen&&S.pen.win!=null?S.pen.win:S.f.g[0]==S.f.g[1]?null:S.f.g[0]>S.f.g[1]?0:1;
 let b=`<h3>Match sesh</h3>`+grid(btn('🏆 '+(win==null?'Draw screen':E(S.t[win].n)+' winner screen'),"show_('winner')",S.screen=='winner'?'y':'green')+btn('Score bar e firun',"show_('bar')"));
 if(tab=='Screen')m.insertAdjacentHTML('afterbegin',b);
 if(tab=='Match'&&(['FT','AET'].includes(S.f.period)||S.pen&&S.pen.win!=null))m.insertAdjacentHTML('afterbegin',b)};
</script>"""

class H(BaseHTTPRequestHandler):
    def send(self, body, kind="text/html", code=200):
        data = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path, _, query = self.path.partition("?")
        if path == "/state":
            d = {"rev": DB["rev"], "now": time.time()}
            if query != "rev=%d" % DB["rev"]:
                d["s"] = DB["s"]
            self.send(json.dumps(d), "application/json")
        else:
            self.send(CONTROL if path == "/control" else OVERLAY)

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        with LOCK:
            if req["rev"] != DB["rev"]:
                return self.send("{}", "application/json", 409)
            DB.update(rev=DB["rev"] + 1, s=req["s"])
            with open(FILE, "w", encoding="utf-8") as f:
                json.dump(DB, f)
            self.send(json.dumps({"rev": DB["rev"]}), "application/json")

    def log_message(self, *args):
        pass

if __name__ == "__main__":
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
    except OSError:
        ip = "LAPTOP-IP"
    print("OBS Browser source : http://localhost:8000/")
    print(f"Phone control      : http://{ip}:8000/control")
    ThreadingHTTPServer(("0.0.0.0", 8000), H).serve_forever()
