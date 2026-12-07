const fs=require('fs'),path=require('path');
const {chromium}=require('/tmp/claude-1006/-home-yjlee-Main/fd0c1a11-487e-4bb7-8894-551613f07ead/scratchpad/pdfgen/node_modules/playwright-core');
const root=__dirname,assets=path.join(root,'quick_assets');let activeBrowser;
(async()=>{
  const browser=await chromium.launch({executablePath:'/tmp/claude-1006/-home-yjlee-Main/fd0c1a11-487e-4bb7-8894-551613f07ead/scratchpad/pdfgen/browsers/chromium-1148/chrome-linux/chrome',headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});activeBrowser=browser;
  const page=await browser.newPage({viewport:{width:1440,height:1050}}),errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto('file://'+path.join(root,'GuardTel_Quick_Review_KO_EN.html'));
  await page.evaluate(()=>document.fonts.ready);
  if(await page.locator('.page').count()!==5)throw Error('Expected five pages');
  for(const [name,lang] of [['한국어','ko'],['English','en'],['한영 / KO+EN','bi']]){
    await page.getByRole('button',{name,exact:true}).click();
    if((await page.evaluate(()=>quickReview.state())).language!==lang)throw Error('Language switch failed');
  }
  await page.locator('#present').click();await page.keyboard.press('ArrowRight');
  if((await page.evaluate(()=>quickReview.state())).index!==1)throw Error('Arrow navigation failed');
  await page.keyboard.press('Escape');
  const layouts={};await page.emulateMedia({media:'print'});
  for(const [lang,suffix] of [['bi','KO_EN'],['en','EN'],['ko','KO']]){
    await page.evaluate(l=>quickReview.setLanguage(l),lang);await page.evaluate(()=>document.fonts.ready);
    layouts[lang]=await page.locator('.page').evaluateAll(pages=>pages.map(s=>{const c=s.querySelector('.content').getBoundingClientRect(),f=s.querySelector('footer').getBoundingClientRect();return{id:s.id,gap:f.top-c.bottom,overflow:c.bottom>f.top-8};}));
    const bad=layouts[lang].filter(p=>p.overflow);
    if(bad.length){for(const b of bad)await page.locator('#'+b.id).screenshot({path:path.join(assets,`overflow-${lang}-${b.id}.png`)});throw Error('Print overflow '+lang+': '+JSON.stringify(bad));}
    await page.pdf({path:path.join(root,`GuardTel_Quick_Review_${suffix}.pdf`),preferCSSPageSize:true,printBackground:true});
    if(lang==='bi')for(const id of ['page-1','page-2','page-3','page-4','page-5'])await page.locator('#'+id).screenshot({path:path.join(assets,id+'-bilingual.png')});
  }
  await page.emulateMedia({media:'screen'});await page.evaluate(()=>quickReview.setLanguage('bi'));
  const mobile=[];
  for(const width of [320,390,768]){await page.setViewportSize({width,height:850});const m=await page.evaluate(()=>({viewport:innerWidth,document:document.documentElement.scrollWidth}));if(m.document>m.viewport+1)throw Error('Mobile overflow '+JSON.stringify(m));mobile.push(m);}
  if(errors.length)throw Error('Browser errors: '+errors.join('; '));
  fs.writeFileSync(path.join(assets,'browser_checks.json'),JSON.stringify({pages:5,languages:['ko','en','bi'],navigation:true,layouts,mobile,errors},null,2));
  await browser.close();
  console.log(JSON.stringify({pages:5,pdf_variants:3,minimum_footer_gap:Math.min(...Object.values(layouts).flat().map(p=>p.gap)),mobile}));
})().catch(async e=>{console.error(e);if(activeBrowser)await activeBrowser.close();process.exitCode=1;});
