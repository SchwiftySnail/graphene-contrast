const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const data=n=>JSON.parse(fs.readFileSync('docs/assets/'+n+'.json'));
(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true});
  try{
    const page=await browser.newPage({viewport:{width:1350,height:975}});
    const errors=[],requests=[];
    page.on('pageerror',error=>errors.push(String(error)));
    page.on('request',req=>requests.push(req.url()));
    await page.goto(process.env.SITE||'http://127.0.0.1:8423/');
    await page.waitForFunction(()=>document.querySelector('#ref').textContent.length>0,null,{timeout:18000});
    await page.screenshot({path:'tmp/desktop.png',fullPage:true});
    const cases=data('cases'), text=sel=>page.locator(sel).innerText();
    const table=fs.readFileSync('docs/results/predictions.csv','utf8').trim().split(/\r?\n/);
    const keys=table.shift().split(',');
    const rows=table.map(line=>Object.fromEntries(line.split(',').map((v,i)=>[keys[i],v])));
    for(const ref of cases){
      await page.selectOption('#sample',ref.stem);
      await page.waitForFunction(()=>!document.querySelector('#sample').disabled);
      const expected=rows.filter(row=>Number(row.flake)===ref.id&&(!Number(row.seed)||Number(row.seed)===ref.seed));
      const checks=await page.evaluate(async ({ref,expected})=>{
        const {measure,regions,change}=await import('./engine.js');
        const load=async url=>{
          const b=await createImageBitmap(await (await fetch('assets/'+url+'.png')).blob());
          const c=document.createElement('canvas');c.width=b.width;c.height=b.height;
          const ctx=c.getContext('2d');ctx.drawImage(b,0,0);return ctx.getImageData(0,0,c.width,c.height);
        };
        const image=await load(ref.stem), mask=await load(ref.stem+'-mask');
        const reg=regions(mask.data,image.width,image.height);
        const models=await (await fetch('assets/models.json')).json();
        return {pixels:reg.count,band:reg.band,results:expected.map(r=>measure(change(image.data,image.width,image.height,r.condition,+r.level,+r.seed),reg,models))};
      },{ref,expected});
      assert.equal(checks.pixels,ref.pixels);assert.equal(checks.band,ref.band);
      assert.equal(expected.length,11);
      checks.results.forEach((v,i)=>{
        const r=expected[i];assert.equal(v.raw,+r.colour);assert.equal(v.relative,+r.contrast);
        const channels=['red','green','blue'];
        [...v.colour,...v.substrate,...v.contrast].forEach((value,j)=>{
          const key=['','s_','c_'][Math.floor(j/3)]+channels[j%3];
          assert.ok(Math.abs(value-Number(r[key]))<1e-6,JSON.stringify([ref.id,i,key,value,r[key]]));
        });
      });
      console.log(ref.stem,'passed',expected.length);
    }
    const first=cases[0];
    await page.selectOption('#sample',first.stem);
    await page.waitForFunction(()=>!document.querySelector('#sample').disabled);
    const orig=await text('#raw');
    await page.focus('#level');await page.keyboard.press('Home');
    assert.equal(await text('#value'),'60%');assert.notEqual(await text('#raw'),orig);
    await page.click('#reset');assert.equal(await text('#raw'),orig);
    await page.click('[data-mode=noise]');await page.focus('#level');await page.keyboard.press('End');
    assert.equal(await text('#value'),'10 / 255');
    await page.click('#reset');
    const before=requests.length;
    await page.click('#open');
    await page.setInputFiles('#imageFile','docs/assets/'+first.stem+'.png');
    for(const mask of ['empty','short','full']){
      await page.setInputFiles('#maskFile','tmp/'+mask+'.png');
      await page.click('#analyse');
      await page.waitForFunction(()=>!document.getElementById('analyse').disabled);
      assert.ok((await text('#problem')).length);
    }
    await page.setInputFiles('#maskFile','docs/assets/'+first.stem+'-mask.png');
    await page.click('#analyse');await page.waitForSelector('#importer',{state:'hidden'});
    assert.equal(await text('#raw'),orig);assert.equal(await text('#ref'),'Unlabelled');
    assert.equal(requests.length,before);assert.deepEqual(errors,[]);
    await page.setViewportSize({width:390,height:844});
    await page.screenshot({path:'tmp/mobile.png',fullPage:true});
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    console.log('Reset, controls, mask validation, no import traffic and phone layout passed.');
  }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
