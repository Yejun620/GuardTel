/* Render the offline report and check real browser layout and interactions. */
const fs = require('fs');
const path = require('path');
const { chromium } = require('/tmp/claude-1006/-home-yjlee-Main/fd0c1a11-487e-4bb7-8894-551613f07ead/scratchpad/pdfgen/node_modules/playwright-core');
const root = __dirname;
const executablePath = process.env.GUARDTEL_CHROME || '/tmp/claude-1006/-home-yjlee-Main/fd0c1a11-487e-4bb7-8894-551613f07ead/scratchpad/pdfgen/browsers/chromium-1148/chrome-linux/chrome';
let activeBrowser;

(async () => {
  const browser = await chromium.launch({executablePath,headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});
  activeBrowser = browser;
  const page = await browser.newPage({viewport:{width:1440,height:1040},deviceScaleFactor:1});
  const errors=[];
  page.on('pageerror', e => errors.push(e.message));
  await page.goto('file://'+path.join(root,'GuardTel_Midpoint_KO_EN.html'));
  await page.evaluate(() => document.fonts.ready);
  await page.waitForFunction(() => window.midpoint !== undefined);
  if (await page.locator('.sheet').count() !== 15) throw Error('Expected 15 pages');
  await page.getByRole('button',{name:'English',exact:true}).click();
  if ((await page.evaluate(() => window.midpoint.state())).language !== 'en') throw Error('English switch failed');
  await page.getByRole('button',{name:'한국어',exact:true}).click();
  if ((await page.evaluate(() => window.midpoint.state())).language !== 'ko') throw Error('Korean switch failed');
  await page.getByRole('button',{name:'한영 / KO+EN',exact:true}).click();
  await page.locator('#coreButton').click();
  if ((await page.evaluate(() => window.midpoint.state())).count !== 8) throw Error('Core mode did not contain eight pages');
  await page.locator('#presentButton').click();
  await page.keyboard.press('ArrowRight');
  if ((await page.evaluate(() => window.midpoint.state())).index !== 1) throw Error('Presentation navigation failed');
  await page.keyboard.press('Escape');
  if ((await page.evaluate(() => window.midpoint.state())).presenting) throw Error('Escape did not exit');
  await page.evaluate(() => { window.midpoint.setCore(false); window.midpoint.setPresentation(false); window.midpoint.setLanguage('bi'); });
  const printLayouts={};
  await page.emulateMedia({media:'print'});
  for (const [lang,suffix] of [['bi','KO_EN'],['en','EN'],['ko','KO']]) {
    await page.evaluate(l => window.midpoint.setLanguage(l),lang);
    await page.evaluate(() => document.fonts.ready);
    const layout=await page.locator('.sheet').evaluateAll(pages => pages.map(s => {
      const content=s.querySelector('.sheet-content').getBoundingClientRect();
      const footer=s.querySelector('footer').getBoundingClientRect();
      return {id:s.id,contentHeight:content.height,available:footer.top-content.top,
              gap:footer.top-content.bottom,overflow:content.bottom>footer.top-6};
    }));
    printLayouts[lang]=layout;
    const bad=layout.filter(l => l.overflow);
    if(bad.length) {
      fs.writeFileSync(path.join(root,'layout_check.json'),JSON.stringify(printLayouts,null,2));
      for(const b of bad)await page.locator('#'+b.id).screenshot({path:path.join(root,'previews',`overflow-${lang}-${b.id}.png`)});
      throw Error('Print overflow in '+lang+': '+JSON.stringify(bad));
    }
    await page.pdf({path:path.join(root,`GuardTel_Midpoint_${suffix}.pdf`),printBackground:true,preferCSSPageSize:true});
    if(lang==='bi') await page.pdf({path:path.join(root,'GuardTel_Midpoint_Core8_KO_EN.pdf'),printBackground:true,preferCSSPageSize:true,pageRanges:'1-2,6,8,10-11,13-14'});
    if(lang==='bi') for(const id of ['overview','support','context','gate-now','storage','sources']) {
      await page.locator('#'+id).screenshot({path:path.join(root,'previews',id+'-bilingual.png')});
    }
    if(lang==='en')await page.locator('#context').screenshot({path:path.join(root,'previews','context-english.png')});
  }
  await page.emulateMedia({media:'screen'});
  await page.evaluate(() => { window.midpoint.setLanguage('bi'); window.midpoint.setCore(false); });
  const mobile=[];
  for(const width of [320,390,768]) {
    await page.setViewportSize({width,height:844});
    const m=await page.evaluate(() => ({viewport:innerWidth,body:document.body.scrollWidth,document:document.documentElement.scrollWidth}));
    if(m.document>m.viewport+1)throw Error('Mobile page overflow: '+JSON.stringify(m));
    mobile.push(m);
  }
  await page.setViewportSize({width:390,height:844});
  await page.locator('#overview').screenshot({path:path.join(root,'previews','mobile-bilingual.png')});
  if(errors.length)throw Error('Browser errors: '+JSON.stringify(errors));
  fs.writeFileSync(path.join(root,'layout_check.json'),JSON.stringify(printLayouts,null,2));
  fs.writeFileSync(path.join(root,'browser_checks.json'),JSON.stringify({pages:15,languages:['bi','en','ko'],
    core_pages:8,presentation_navigation:true,language_switches:true,mobile,console_errors:errors,
    checked_at:new Date().toISOString()},null,2));
  await browser.close();
  console.log(JSON.stringify({full_pdfs:3,pages_each:15,core_pdf_pages:8,minimum_footer_gap:Math.min(...Object.values(printLayouts).flat().map(p=>p.gap)),mobile}));
})().catch(async e => { console.error(e); if(activeBrowser)await activeBrowser.close(); process.exitCode=1; });
