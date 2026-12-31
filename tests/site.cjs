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
    // Check the on-screen workflow as well as numerical agreement with Python.
    const press=key=>page.keyboard.press(key);
    const selected=()=>page.inputValue('#sample');
    const ready=()=>page.waitForFunction(()=>!document.querySelector('#sample').disabled);
    const size=()=>page.locator('#photo').evaluate(el=>[el.width,el.height]);
    const frame=()=>page.locator('#photo').evaluate(el=>el.toDataURL());
    const noOverflow=async()=>assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    const originalFrame=await frame();
    await page.focus('#previous');await press('Enter');await ready();
    assert.equal(await selected(),cases.at(-1).stem);
    assert.equal(await page.evaluate(()=>document.activeElement.id),'previous');
    await page.click('#next');await ready();
    assert.equal(await selected(),first.stem);
    await page.click('#ticks button:first-child');
    assert.equal(await text('#value'),'60%');
    assert.equal(await text('#raw'),'4L');
    assert.equal(await text('#relative'),'2L');
    assert.equal(await text('#accuracy .bar:first-child b'),'25.8%');
    assert.equal(await text('#flips .bar:last-child b'),'5.8%');
    await page.click('#compare');
    assert.ok(await page.isVisible('#before'));
    assert.equal(await page.locator('#before').evaluate(el=>el.toDataURL())===originalFrame,true);
    assert.notEqual((await frame())===originalFrame,true);
    await page.focus('#wipe');await press('ArrowRight');await press('End');
    assert.equal(await page.inputValue('#wipe'),'95');
    await press('Home');assert.equal(await page.inputValue('#wipe'),'5');
    await page.click('#compare');
    await page.click('#overlay');
    assert.equal(await page.isChecked('#overlay'),false);
    await page.click('#zoom');
    const [width,height]=await size();
    assert.ok(width>1000 && height>1000);
    await page.click('#reset');
    assert.equal(await page.isChecked('#overlay'),true);
    assert.equal(await page.isVisible('#before'),false);
    assert.ok((await frame())===originalFrame);
    await page.click('[data-mode=blur]');
    await page.focus('#level');await press('End');
    assert.equal(await text('#value'),'2 px');
    await page.click('#measurements summary');
    assert.equal(await page.locator('#features tbody tr').count(),3);
    for(const link of await page.locator('a[download]').all()){
      const url=await link.getAttribute('href');
      assert.ok(fs.existsSync('docs/'+url));
    }
    assert.equal(await page.locator('a[download]').count(),3);
    await page.click('#measurements summary');
    await page.click('#reset');
    await page.focus('#open');await press('Enter');await press('Escape');
    await page.waitForSelector('#open:focus');
    console.log('Examples, estimates, charts, comparison, zoom, controls, measurements and focus passed.');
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
    assert.equal(await page.locator('#downloads a').count(),0);
    await page.click('#next');await ready();
    assert.equal(await selected(),first.stem);
    await page.click('#ticks button:first-child');
    await page.click('#compare');
    await page.locator('#measurements summary').click();
    for (const width of [320,375,390,600,768,900,1024,1440]){
      await page.setViewportSize({width,height:850});
      await noOverflow();
    }
    await page.setViewportSize({width:390,height:844});
    await page.screenshot({path:'tmp/mobile-compare.png',fullPage:true});
    await page.setViewportSize({width:1350,height:950});
    await page.screenshot({path:'tmp/compare.png',fullPage:true});
    await page.click('a[href="#results"]');
    assert.ok(page.url().endsWith('#results'));
    await page.goto(new URL('#'+cases[2].stem,page.url()).href);
    await page.waitForFunction(stem=>document.querySelector('#sample').value===stem,cases[2].stem);
    await ready();
    assert.deepEqual(errors,[]);
    console.log('Reset, controls, mask validation, no import traffic, deep links and eight screen widths passed.');
  }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
