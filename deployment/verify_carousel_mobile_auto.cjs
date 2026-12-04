const {chromium,expect}=require('../frontend/node_modules/@playwright/test');
const fs=require('node:fs');
(async()=>{
 const browser=await chromium.launch();
 try {
  const context=await browser.newContext({viewport:{width:390,height:844},isMobile:true,hasTouch:true});
  const page=await context.newPage();page.setDefaultTimeout(45000);
  await page.goto('https://guiacomararaquara.com.br/',{waitUntil:'domcontentloaded'});
  await expect(page.locator('#gca-page-loading')).toHaveCount(0,{timeout:45000});
  const track=page.locator('[data-carousel-track]');
  await track.scrollIntoViewIfNeeded();
  await expect.poll(()=>track.evaluate(node=>node.scrollLeft),{timeout:12000}).toBeGreaterThan(250);
  await page.getByRole('button',{name:'Destaque anterior',exact:true}).tap();
  await expect.poll(()=>track.evaluate(node=>node.scrollLeft)).toBeLessThan(5);
  await expect.poll(()=>track.evaluate(node=>node.scrollLeft),{timeout:12000}).toBeGreaterThan(250);
  await track.dispatchEvent('touchstart');
  await track.evaluate(node=>node.scrollTo({left:0,behavior:'instant'}));
  await track.dispatchEvent('touchend');
  await expect.poll(()=>track.evaluate(node=>node.scrollLeft),{timeout:12000}).toBeGreaterThan(250);
  await page.getByRole('button',{name:'Pausar destaques',exact:true}).tap();
  await expect(page.getByRole('button',{name:'Retomar destaques',exact:true})).toHaveAttribute('aria-pressed','true');
  await page.waitForTimeout(600);
  const stopped=await track.evaluate(node=>node.scrollLeft);
  await page.clock.install();await page.clock.fastForward(12000);
  expect(await track.evaluate(node=>node.scrollLeft)).toBe(stopped);
  await page.clock.resume();
  await page.getByRole('button',{name:'Retomar destaques',exact:true}).tap();
  await expect.poll(()=>track.evaluate(node=>node.scrollLeft),{timeout:12000}).not.toBe(stopped);
  const output='docs/records/2026-10-15-carousel-mobile-auto';
  await page.screenshot({path:output+'/mobile.png'});
  const record={mobileAutoRotation:true,resumesAfterTouchArrow:true,resumesAfterSwipe:true,explicitPauseRespected:true,explicitResumeWorks:true};
  fs.writeFileSync(output+'/verification.json',JSON.stringify(record,null,2));console.log(JSON.stringify(record));
 } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exit(1);});
