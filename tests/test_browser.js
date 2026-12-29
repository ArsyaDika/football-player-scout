// Browser smoke tests. Usage: NODE_PATH=$(npm root -g) node tests/test_browser.js build/v7.html
const {chromium}=require('playwright');
const file='file://'+require('path').resolve(process.argv[2]||'build/v7.html');
let fail=0;const ok=(c,m)=>{console.log((c?'ok   ':'FAIL ')+m);if(!c)fail++};
(async()=>{const b=await chromium.launch();
for(const [w,h] of [[1440,900],[390,844]]){
 const pg=await b.newPage({viewport:{width:w,height:h}});const err=[];
 pg.on('pageerror',x=>err.push(x.message));pg.on('console',m=>{if(m.type()==='error')err.push(m.text())});
 await pg.addInitScript(()=>{try{localStorage.setItem('tne7_tour','1')}catch(e){}});await pg.goto(file);await pg.waitForTimeout(800);
 ok(await pg.$eval('#v-find',n=>!n.classList.contains('hide')),w+': Findings is the default tab');
 ok((await pg.textContent('#v-find')).length>500,w+': Findings has content');
 for(const t of ['find','tool','case','corr','method','short','imp']){
  await pg.click('#tabs button[data-t='+t+']');await pg.waitForTimeout(250);
  const sw=await pg.evaluate(()=>document.documentElement.scrollWidth);
  ok(sw<=w,w+': tab '+t+' no horizontal overflow (scrollWidth '+sw+')');}
 await pg.click('#tabs button[data-t=tool]');
 for(const r of ['GK','CB','FB','DM','CM','W','AM','ST']){await pg.click('#roles button[data-r='+r+']');await pg.waitForTimeout(150);
  ok((await pg.textContent('#banner')).length>0,w+': role '+r+' renders');}
 if(w===1440){
  const cnt=async()=>+((await pg.textContent('#fun')).match(/in data[^0-9]*(\d+)/)||[0,-1])[1];
  await pg.click('#roles button[data-r=FB]');await pg.waitForTimeout(200);const both=await cnt();
  await pg.click('#sides button[data-sd=L]');await pg.waitForTimeout(200);const l=await cnt();
  await pg.click('#sides button[data-sd=R]');await pg.waitForTimeout(200);const r2=await cnt();
  ok(l>0&&r2>0&&Math.abs(l+r2-both)<=4,'side split: left '+l+' + right '+r2+' ≈ both '+both+' (club exclusion may differ by a few)');
  await pg.click('#roles button[data-r=ST]');await pg.waitForTimeout(200);
  ok((await pg.$$eval('#sugg button',n=>n.length))>=5,'dynamic suggestions present for ST');
  await pg.click('#wiz');await pg.click('[data-wr=CB]');await pg.click('[data-wf=left]');await pg.check('#wz1');await pg.check('#wz2');await pg.click('#wzgo');await pg.waitForTimeout(400);
  ok(/\d+\s*finalists/.test(await pg.textContent('#banner')),'guided search (left-footed CB, clean sheets 0.3, win 50%) yields finalists');
  await pg.click('#roles button[data-r=ST]');await pg.waitForTimeout(200);
  {const u=pg.url();const p2=await b.newPage({viewport:{width:1440,height:900}});await p2.addInitScript(()=>{try{localStorage.setItem('tne7_tour','1')}catch(e){}});await p2.goto(u);await p2.waitForTimeout(900);await p2.click('#tabs button[data-t=tool]');
   ok((await p2.textContent('#banner'))===(await pg.textContent('#banner')),'share link restores the same finalists');await p2.close()}
  {await pg.click('#shr');await pg.click('#shr0');await pg.waitForTimeout(300);
   ok(!(await pg.$eval('#modal',n=>n.classList.contains('on')))&&(await pg.$$eval('#filters .frow',n=>n.length))>=5,'Reset to default restores the default tests');}
  await pg.click('#tourbtn');ok((await pg.$$('.tour')).length===1,'tutorial opens');await pg.click('.tour [data-a=n]');await pg.waitForTimeout(300);ok((await pg.$$('.hl')).length===1,'tutorial highlights a section');await pg.keyboard.press('Escape');ok((await pg.$$('.tour')).length===0,'Esc closes the tutorial');
  await pg.click('#v-tool section.card > h2 .qm');ok((await pg.$$('.tour')).length===1,'section help button opens a one-step tutorial');await pg.click('.tour [data-a=x]');
  await pg.click('#roles button[data-r=W]');await pg.selectOption('#addf','lg:U:CL');await pg.waitForTimeout(200);ok(await pg.$$eval('#filters .frow b',n=>n.some(x=>/Location/.test(x.textContent))),'location filter can be added');
  const base=await pg.textContent('#banner');
  await pg.check('#oth');await pg.waitForTimeout(400);
  {const r=await pg.evaluate(()=>{applyRole('CB',null);S.F=[];addFilter('cr','ccs');addFilter('cr','st15');go();const n=[...document.querySelectorAll('#addf option')].filter(o=>/^cr:/.test(o.value)).length;return {n,fin:CUR.fin.length,okAll:CUR.fin.every(p=>p.cr&&p.cr.ccs>=35&&p.cr.st15>=3)}});
  ok(r.n>=10&&r.fin>0&&r.okAll,'career tests: menu group present and filters apply ('+r.fin+' finalists)');}
  ok(await pg.$eval('#othn',n=>n.style.display!=='none'&&/other-league/.test(n.textContent)),'other-leagues toggle shows live count note');
  await pg.evaluate(()=>{document.querySelectorAll('#filters input[data-on]').forEach(i=>{if(!/Market|Minutes|Age|speed|Goals|Assists/i.test(i.parentElement.textContent)&&i.checked)i.click()})});
  await pg.waitForTimeout(400);
  ok(/\d+\s*finalists/.test(await pg.textContent('#banner')),'other-leagues relaxed filters give finalists');
  await pg.uncheck('#oth');await pg.waitForTimeout(300);
  ok(!(await pg.$eval('#othn',n=>n.style.display!=='none')),'toggle off hides the note');}
 ok(err.length===0,w+': no console/page errors '+JSON.stringify(err.slice(0,2)));
 await pg.close();}
await b.close();console.log(fail?fail+' FAILED':'all passed');process.exit(fail?1:0)})()
