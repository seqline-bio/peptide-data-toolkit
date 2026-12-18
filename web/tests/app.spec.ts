import {test,expect,Page} from '@playwright/test'
import {readFileSync} from 'node:fs'
async function start(page:Page,tool='check'){
  await page.goto('/#'+tool)
  await expect(page.locator('#results')).toBeVisible()
}
async function download(page:Page,fmt:string){
  await page.locator('#exportBtn').click()
  const [dl]=await Promise.all([page.waitForEvent('download'),page.locator('[data-fmt="'+fmt+'"]').click()])
  return readFileSync(await dl.path())
}
test('COA findings show evidence, filters do not alter export',async({page})=>{
  await start(page)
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
  await page.locator('#try').click()
  await expect(page.locator('#results')).toBeVisible()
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
  await expect(page.locator('#rows')).toContainText('DEMO-LOT-70')
  await page.locator('.pill.unknown').click()
  await expect(page.locator('#rows')).toContainText('Missing packing list lot')
  await expect(page.locator('#rows tr')).toHaveCount(1)
})
test('two files with identical names show earlier and later values side by side',async({page})=>{
  await start(page,'compare')
  const select=page.locator('input[type=file]')
  for(const [i,name] of ['coa','revised'].entries())
    await select.nth(i).setInputFiles({name:'file.csv',mimeType:'text/csv',buffer:readFileSync('examples/'+name+'.csv')})
  await expect(page.locator('#rows')).toContainText('B - file.csv')
  await page.locator('.pill.review').click()
  await page.locator('#rows tr').first().click()
  await expect(page.locator('dialog .changed')).toHaveCount(4)
  await expect(page.locator('dialog')).toContainText('2025-02-17')
  await expect(page.locator('dialog')).toContainText('2025-02-12')
})
test('invalid CSV is recoverable and HTML-like input is inert',async({page})=>{
  await start(page)
  const send=(s:string)=>page.locator('input[type=file]').setInputFiles({name:'private.csv',mimeType:'text/csv',buffer:Buffer.from(s)})
  await send('lot,lot_id\n007,007')
  await expect(page.locator('#error')).toContainText('Multiple columns')
  await send('lot,report_number,test_date\n<img src=x>,R-13,2026-02-03')
  await expect(page.locator('#rows')).toContainText('<img src=x>')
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
  await expect(page.locator('h1')).toHaveText('Review rules')
})
