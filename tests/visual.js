const fs=require('fs');
/* 시각 요소 순수 함수 점검(52주 위치·배지 색·오늘 손익·VIX 구간).  실행:  node tests/visual.js   (레포 루트에서) */
const html=fs.readFileSync(process.argv[2]||'index.html','utf8');
const js=html.split('<script>').pop().split('</script>')[0];
const grab=re=>{const m=js.match(re); if(!m) throw new Error('missing '+re); return m[0];};
for(const f of ['pos52','badgeColor','dayPL','vixBand'])
  (0,eval)(grab(new RegExp('function '+f+'\\([\\s\\S]*?\\n}')).replace('function '+f,'globalThis.'+f+'=function'));
let ok=0,bad=0; const t=(n,c)=>{ if(c){ok++;console.log('□',n);} else {bad++;console.log('■',n);} };
const near=(a,b)=>a!=null&&Math.abs(a-b)<1e-9;

t('52주 가운데',near(pos52(150,100,200),50));
t('52주 저점 아래는 0',near(pos52(90,100,200),0));
t('52주 고점 위는 100',near(pos52(250,100,200),100));
t('고=저면 50',near(pos52(100,100,100),50));
t('값 없으면 null',pos52(0,100,200)===null&&pos52(150,null,200)===null);

const PAL=['#D9542B','#3A2F26','#2E5E8A','#5B7F4A','#8E5A9B','#B8862E','#2F7D7A','#7A6A58'];
t('배지 색 같은 코드 같은 색',badgeColor('069500')===badgeColor('069500')&&badgeColor('spy')===badgeColor('SPY'));
t('배지 색 팔레트 안',['069500','360750','SPY','QQQ','',null].every(c=>PAL.includes(badgeColor(c))));
t('배지 색 여러 가지',new Set(['069500','360750','SPY','QQQ','SCHD','133690','379800','JEPI'].map(badgeColor)).size>=3);

// 국내 10주 × +100원 = +1000, 미국 2주 × +$1 × 1300 = +2600 → 3600. 평가 12000+260000 = 272000, 어제 268400
const d=dayPL([{price:1200,change:100,qty:10,val:12000,isUS:false},{price:100,change:1,qty:2,val:260000,isUS:true},
               {price:0,change:5,qty:3,val:0,isUS:false}],1300);
t('오늘 손익 금액',near(d.pl,3600));
t('오늘 손익 % (어제 평가금 대비)',near(d.pct,3600/268400*100));
t('보유 없으면 pct null',dayPL([],1300).pct===null&&dayPL([],1300).pl===0);

t('VIX 14.99 낮음',vixBand(14.99)===0);
t('VIX 15 보통',vixBand(15)===1);
t('VIX 25 보통',vixBand(25)===1);
t('VIX 25.01 높음',vixBand(25.01)===2);

console.log(`\n${ok} 통과, ${bad} 실패`); process.exit(bad?1:0);
