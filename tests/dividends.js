const fs=require('fs');
/* 배당 원천징수 계산 시험.  실행:  node tests/dividends.js   (레포 루트에서)
   해외투자 ETF 는 15.4% '최대치' 로 계산하고 fwt 표시만 붙는지,
   국내 ETF·개별주·미국·연금계좌는 그대로인지 본다. */
const html=fs.readFileSync(process.argv[2]||'index.html','utf8');
const js=html.split('<script>').pop().split('</script>')[0];
const grab=re=>{const m=js.match(re); if(!m) throw new Error('missing '+re); return m[0];};
globalThis.DIV_WHT=0.154; globalThis.US_DIV_WHT=0.15; globalThis.FX=1400; globalThis.HIDIV={};
globalThis.KR={
  '360750':{assetClass:'국내ETF·주식',mkt:'해외'},       // TIGER 미국S&P500
  '0000X0':{assetClass:'국내ETF·혼합자산',mkt:'국내&해외'},
  '0000Y0':{assetClass:'국내ETF·주식',mkt:'해외'},       // 과표 미확인
  '069500':{assetClass:'국내ETF·주식',mkt:'국내'},       // KODEX 200
  '005930':{assetClass:'국내 주식',market:'KOSPI'}};
globalThis.DIV={
  '360750':{code:'360750',real:200,annual:200,tax:150},
  '0000X0':{code:'0000X0',real:100,annual:100,tax:40},
  '0000Y0':{code:'0000Y0',real:100,annual:100,tax:null},
  '069500':{code:'069500',real:1500,annual:1500,tax:1500},
  '005930':{code:'005930',real:1444,annual:1444,tax:null,kind:'국내주식'}};
globalThis.USDIV={AAPL:{dpsUsd:1,hist:[]}};
for(const f of ['isFtcEtf','acctTaxKind','divRows','divWht'])
  (0,eval)(grab(new RegExp('function '+f+'\\([\\s\\S]*?\\n}')).replace('function '+f,'globalThis.'+f+'=function'));
let ok=0,bad=0; const eq=(n,a,b,t=1e-6)=>{ if(Math.abs(a-b)<=t){ok++;console.log('□',n,a);} else {bad++;console.log('■',n,'got',a,'want',b);} };

const H=(acct,code,qty,isUS=false)=>({acct,code,qty,isUS});
const {list}=divRows([
  H('일반계좌','360750',100), H('일반계좌','0000X0',10), H('일반계좌','0000Y0',10),
  H('일반계좌','069500',10), H('일반계좌','005930',10), H('일반계좌','AAPL',10,true),
  H('연금저축1','360750',100), H('ISA','360750',100)]);
const at=(a,c)=>list.find(x=>x.r.acct===a&&x.r.code===c);

// 분류: 시장이 '해외'·'국내&해외' 인 ETF 만
eq('해외 ETF 분류',+isFtcEtf('360750'),1);
eq('국내&해외 ETF 분류',+isFtcEtf('0000X0'),1);
eq('국내 ETF 는 아님',+isFtcEtf('069500'),0);
eq('개별주는 아님',+isFtcEtf('005930'),0);
eq('모르는 코드는 아님',+isFtcEtf('ZZZZZZ'),0);
eq('소문자 코드도 같은 결과',+isFtcEtf('0000x0'),1);
// 일반계좌 원천징수 (손계산)
eq('해외 ETF 과표 100주×150 ×15.4% = 2,310 (최대치)',divWht(at('일반계좌','360750')),2310);
eq('  fwt 표시',+at('일반계좌','360750').fwt,1);
eq('국내&해외 ETF 10주×40 ×15.4% = 61.6',divWht(at('일반계좌','0000X0')),61.6);
eq('해외 ETF 과표 미확인 → 전액 10주×100 ×15.4% = 154',divWht(at('일반계좌','0000Y0')),154);
eq('국내 ETF 10주×1,500 ×15.4% = 2,310',divWht(at('일반계좌','069500')),2310);
eq('  fwt 없음',+!!at('일반계좌','069500').fwt,0);
eq('개별주 10주×1,444 ×15.4% = 2,223.76',divWht(at('일반계좌','005930')),2223.76);
eq('  fwt 없음',+!!at('일반계좌','005930').fwt,0);
eq('미국 $1×10×1,400 ×15% = 2,100',divWht(at('일반계좌','AAPL')),2100);
eq('  fwt 없음',+!!at('일반계좌','AAPL').fwt,0);
// 연금·ISA 는 지급 시점 징수 없음 (fwt 가 붙어도 0)
eq('연금저축 해외 ETF 0원',divWht(at('연금저축1','360750')),0);
eq('ISA 해외 ETF 0원',divWht(at('ISA','360750')),0);
console.log(`\n${ok} 통과 / ${bad} 실패`); process.exit(bad?1:0);
