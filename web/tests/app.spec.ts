import {test,expect,Page} from '@playwright/test'
import {readFileSync} from 'node:fs'
async function start(page:Page,tool='check'){
  await page.goto('/#'+tool)
  await expect(page.locator('#results')).toBeVisible()
  await expect(page.locator('#demoNotice')).toBeVisible({visible:tool!=='convert'})
}
async function download(page:Page,fmt:string){
  await page.locator('#exportBtn').click()
  const [dl]=await Promise.all([page.waitForEvent('download'),page.locator('[data-fmt="'+fmt+'"]').click()])
  return readFileSync(await dl.path())
}
test('COA findings show evidence, filters do not alter export',async({page})=>{
  await start(page)
  const notice=page.locator('#demoNotice')
  await expect(notice).toHaveText('Demo data · Fictional records with intentional errors to demonstrate validation.')
  await expect(page.locator('#rows tr')).toHaveCount(3)
  await page.locator('.pill.conflict').click()
  await expect(page.locator('#rows tr')).toHaveCount(2)
  await page.locator('#search').fill('LOT-08')
  await expect(page.locator('#rows tr')).toHaveCount(1)
  await page.locator('#rows tr').first().click()
  await expect(page.locator('dialog')).toContainText('Birch')
  await page.keyboard.press('Escape')
  const rows=JSON.parse((await download(page,'json')).toString())
  expect(rows.map((r:any)=>r.code)).toEqual(['CONSISTENT','DATE_ORDER','OUTSIDE_CRITERION'])
  await page.getByLabel('Clear input file').click()
  await expect(page.locator('#results')).toBeHidden()
  await expect(notice).toBeHidden()
  await page.locator('#try').click()
  await expect(page.locator('#results')).toBeVisible()
  await expect(notice).toBeVisible()
})
test('offline worker handles XLSX round-trip and preserves identifiers',async({page,context})=>{
  const traffic:string[]=[]
  context.on('request',r=>{if(r.method()!=='GET'||!r.url().startsWith('http://127.0.0.1:18766/'))traffic.push(r.method()+' '+r.url())})
  await start(page,'convert')
  await page.evaluate(()=>navigator.serviceWorker.ready.then(()=>true))
  await page.waitForFunction(()=>Boolean(navigator.serviceWorker.controller))
  await context.setOffline(true)
  await page.reload()
  await expect(page.locator('#rows')).toContainText('000072')
  const bytes=await download(page,'xlsx')
  expect(bytes.slice(0,2).toString()).toBe('PK')
  await page.locator('input[type=file]').setInputFiles({name:'mydata.xlsx',mimeType:'application/octet-stream',buffer:bytes})
  await expect(page.locator('.summary')).toContainText('Local file')
  const rows=JSON.parse((await download(page,'json')).toString())
  expect(rows[0].lot_id).toBe('000072')
  expect(rows[0].hplc_peak_area_pct).toBeUndefined()
  expect(rows[0].purity_percent).toBe('98.5')
  expect((await download(page,'csv')).toString()).toContain('lot_id')
  expect(traffic).toEqual([])
})
test('receipt discrepancies and insufficient evidence are separated',async({page})=>{
  await start(page,'trace')
  await expect(page.locator('#total')).toHaveText('4 of 4 linked')
  await expect(page.locator('#rows tr')).toHaveCount(4)
  await expect(page.locator('#rows')).toContainText('DEMO-LOT-70')
  await page.locator('#search').fill('PO-1044')
  await expect(page.locator('#rows tr')).toHaveCount(1)
  await page.locator('#rows tr').click()
  await expect(page.locator('dialog .trail')).toContainText('DEMO-LOT-11')
  await expect(page.locator('dialog')).toContainText('trace-demo.xlsx#Receipts · Row 5')
  await expect(page.locator('dialog')).toContainText('trace-demo.xlsx#COAs · Row 2')
  await page.locator('dialog summary').filter({hasText:'Linked COA'}).click()
  await expect(page.locator('dialog details[open]')).toContainText('DEMO-COA-10')
  await page.keyboard.press('Escape')
  await page.locator('#search').fill('')
  await page.locator('.pill.unknown').click()
  await expect(page.locator('#rows')).toContainText('Missing packing list lot')
  await expect(page.locator('#rows tr')).toHaveCount(1)
  const findings=JSON.parse((await download(page,'json')).toString())
  expect(findings.map((f:any)=>f.report_row)).toEqual([5,4,3,2])
  expect(findings[3].code).toBe('REPORT_LOT_MISMATCH')
  expect((await download(page,'xlsx')).slice(0,2).toString()).toBe('PK')
})
test('offline trace templates and two-file samples stay separate from local input',async({page,context})=>{
  await start(page,'trace')
  await page.waitForFunction(()=>Boolean(navigator.serviceWorker.controller))
  await context.setOffline(true)
  const [template]=await Promise.all([page.waitForEvent('download'),page.getByRole('link',{name:'Excel template'}).click()])
  expect(readFileSync(await template.path())).toEqual(readFileSync('examples/trace-template.xlsx'))
  await page.locator('#twoFiles').click()
  await expect(page.locator('.filename')).toHaveCount(2)
  await expect(page.locator('#rows')).toContainText('DEMO-LOT-11')
  const file=(data:string)=>({name:'data.csv',mimeType:'text/csv',buffer:Buffer.from(data)})
  const fields=page.locator('input[type=file]')
  await fields.nth(0).setInputFiles(file('issuer,coa_id,label_lot,coa_lot,packing_list_lot\nTest Mill,R9,001,001,001'))
  await expect(page.locator('#demoNotice')).toBeHidden()
  await expect(page.locator('.filename')).toHaveCount(1)
  await expect(page.locator('#results')).toBeHidden()
  await fields.nth(1).setInputFiles(file('issuer,report_number,lot_id\nTest Mill,R9,002'))
  await expect(page.locator('#total')).toHaveText('1 of 1 linked')
  await expect(page.locator('#demoNotice')).toBeHidden()
  await expect(page.locator('#rows')).toContainText('002')
  const [finding]=JSON.parse((await download(page,'json')).toString())
  expect(finding).toMatchObject({source:'A - data.csv',report_source:'B - data.csv',report_lot:'002',label_lot:'001'})
  await page.locator('#oneFile').click()
  await expect(page.locator('#rows')).toContainText('Receipt only')
  await expect(page.locator('#rows')).not.toContainText('002')
  await fields.first().setInputFiles('examples/trace-demo.xlsx')
  await expect(page.locator('#total')).toHaveText('4 of 4 linked')
  await expect(page.locator('#demoNotice')).toBeHidden()
  await fields.first().setInputFiles('examples/trace-template.xlsx')
  await expect(page.locator('#error')).toContainText('no data records')
  await expect(page.locator('#results')).toBeHidden()
})
test('two files with identical names show earlier and later values side by side',async({page})=>{
  await start(page,'compare')
  const select=page.locator('input[type=file]')
  for(const [i,name] of ['coa','revised'].entries())
    await select.nth(i).setInputFiles({name:'file.csv',mimeType:'text/csv',buffer:readFileSync('examples/'+name+'.csv')})
  await expect(page.locator('#rows')).toContainText('B - file.csv')
  await expect(page.locator('#demoNotice')).toBeHidden()
  await page.locator('.pill.review').click()
  await page.locator('#rows tr').first().click()
  await expect(page.locator('dialog .changed')).toHaveCount(4)
  await expect(page.locator('dialog')).toContainText('2025-02-17')
  await expect(page.locator('dialog')).toContainText('2025-02-12')
})
test('invalid CSV is recoverable and HTML-like input is inert',async({page})=>{
  await start(page)
  const send=(s:string)=>page.locator('input[type=file]').setInputFiles({name:'coa.csv',mimeType:'text/csv',buffer:Buffer.from(s)})
  await send('lot,lot_id\n007,007')
  await expect(page.locator('#error')).toContainText('Multiple columns')
  await expect(page.locator('#demoNotice')).toBeHidden()
  await send('lot,report_number,test_date\n<img src=x>,R-13,2026-02-03')
  await expect(page.locator('#rows')).toContainText('<img src=x>')
  await expect(page.locator('#demoNotice')).toBeHidden()
  await expect(page.locator('#rows img')).toHaveCount(0)
})
test('four tools fit phones, tablets and desktops with working docs',async({page})=>{
  for(const tool of ['check','trace','compare','convert']){
    await start(page,tool)
    for(const width of [320,390,768,1024,1440]){
      await page.setViewportSize({width,height:900})
      expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true)
    }
  }
  await page.goto('/docs/')
  await page.getByRole('link',{name:'Review rules'}).first().click()
  await expect(page.locator('h1')).toHaveText('Peptide COA Review Rules')
})

test('static pages expose distinct titles, canonicals, accessible links and metadata without JS',async({browser,request})=>{
  const urls=['/','/batch-traceability/','/coa-comparison/','/data-converter/','/docs/','/docs/data/','/docs/rules/']
  const base='https://tools.seqline.bio'
  const mainLinks:Record<string,string>={
    '/':'/peptide-coa-hplc-ms-explained#coa-field-guide',
    '/batch-traceability/':'/current-batch-coa-before-payment#lot-mismatch',
    '/coa-comparison/':'/resources#tool-documents',
    '/data-converter/':'/resources#tool-traceability',
    '/docs/':'/quality#report-sources',
    '/docs/data/':'/resources#tool-receiving',
    '/docs/rules/':'/resources#tool-discrepancy',
  }
  const sampleValues:Record<string,string[]>={
    '/':['NMT 3%', 'Test predates manufacture', '3.5%'],
    '/batch-traceability/':['DEMO-LOT-07','DEMO-LOT-70','DEMO-LOT-10','DEMO-LOT-11'],
    '/coa-comparison/':['2025-02-12','2025-02-17','3.5%'],
    '/data-converter/':['batch_id','lot_id','000072','purity_percent'],
  }
  const map=await (await request.get('/sitemap.xml')).text()
  expect([...map.matchAll(/<loc>([^<]+)<\/loc>/g)].map(m=>m[1])).toEqual(urls.map(url=>base+url))
  expect(await (await request.get('/robots.txt')).text()).toContain('Sitemap: '+base+'/sitemap.xml')
  expect(await (await request.get('/llms.txt')).text()).toContain(base+'/batch-traceability/')
  expect((await request.get('/share.png')).headers()['content-type']).toContain('image/png')
  const context=await browser.newContext({javaScriptEnabled:false,baseURL:'http://127.0.0.1:18766'})
  const page=await context.newPage()
  const titles=new Set(), summaries=new Set()
  for(const path of urls){
    await page.goto(path)
    await expect(page.locator('h1')).toHaveCount(1)
    await expect(page.locator('link[rel="canonical"]')).toHaveAttribute('href',base+path)
    await expect(page.locator('meta[property="og:url"]')).toHaveAttribute('content',base+path)
    await expect(page.locator('meta[property="og:image"]')).toHaveAttribute('content',base+'/share.png')
    await expect(page.locator('main a[href="https://seqline.bio'+mainLinks[path]+'"]')).toBeVisible()
    await expect(page.locator('meta[name="robots"][content*="noindex" i]')).toHaveCount(0)
    const links=await page.locator('a[href]').evaluateAll(nodes=>nodes.map(a=>(a as HTMLAnchorElement).href))
    expect(links.filter(href=>/\/#(check|trace|compare|convert)$/.test(href))).toEqual([])
    const description=await page.locator('meta[name="description"]').getAttribute('content')
    expect(description?.length).toBeGreaterThan(60)
    summaries.add(description)
    titles.add(await page.title())
    const data=JSON.parse((await page.locator('script[type="application/ld+json"]').textContent())!)
    if(path.startsWith('/docs/')){
      expect(data.about['@id']).toBe(base+'/#app')
      expect(data.url).toBe(base+path)
      expect(data.version).toBe(JSON.parse(readFileSync('package.json','utf8')).version)
      expect(links).toContain(new URL('/batch-traceability/',page.url()).href)
    }else{
      const app=data['@graph'].find((item:Record<string,string>)=>item['@type']==='WebApplication')
      expect(app['@id']).toBe(base+'/#app')
      await expect(page.locator('.version')).toHaveText('v'+app.softwareVersion)
      await expect(page.locator('#tools a')).toHaveCount(4)
      await expect(page.locator('#lead')).toBeVisible()
      await expect(page.locator('#privacy')).toBeHidden()
      if(path==='/batch-traceability/'){
        await expect(page.locator('#traceOptions a')).toBeVisible()
        await expect(page.locator('.traceModes')).toBeHidden()
      }else{
        await expect(page.locator('.inputbox')).toBeHidden()
      }
      await expect(page.locator('#results[data-nosnippet] .tableWrap[data-nosnippet]')).toHaveCount(1)
      await expect(page.locator('[data-nosnippet] #example')).toHaveCount(0)
      const example=page.locator('#example table')
      await expect(example.locator('caption')).toHaveText(/^Fictional /)
      await expect(example.locator('th[scope="col"]')).toHaveCount(3)
      await expect(example.locator('tbody tr')).toHaveCount(3)
      for(const value of sampleValues[path])await expect(example).toContainText(value)
    }
    await page.setViewportSize({width:320,height:780})
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true)
  }
  expect(titles.size).toBe(urls.length)
  expect(summaries.size).toBe(urls.length)
  await context.close()
})

test('legacy links and canonical tool navigation work offline without stale headings',async({page,context})=>{
  await start(page,'trace')
  await expect(page).toHaveURL(/\/batch-traceability\/$/)
  await expect(page.locator('h1')).toHaveText('Peptide Batch Traceability')
  await expect(page.locator('#reviewNote')).toContainText('report number match')
  await page.waitForFunction(()=>Boolean(navigator.serviceWorker.controller))
  await context.setOffline(true)
  for(const route of ['compare','convert','check']){
    await page.locator('[data-tool="'+route+'"]').click()
    await expect(page.locator('#results')).toBeVisible()
    await expect(page.locator('[aria-current="page"]')).toHaveAttribute('data-tool',route)
    expect(await page.title()).toContain('Peptide Data Toolkit')
  }
  await page.locator('input[type=file]').setInputFiles({name:'example.csv',mimeType:'text/csv',
    buffer:Buffer.from('lot_id,report_number,test_item,acceptance_criteria,reported_result\nA,R1,Example,NMT 10 ppm,ND')})
  await expect(page.locator('#reviewNote')).toContainText('does not indicate a failed test')
  await expect(page.locator('#demoNotice')).toBeHidden()
  await expect(page.locator('#rows')).not.toContainText('Fictional example')
})
