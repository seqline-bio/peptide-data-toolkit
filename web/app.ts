import {icon, node, get, button, type Row} from './ui'
import {comparisonFilters, tones, comparisonRow, comparisonDetails, groupComparisons} from './comparison'
import {mappingEditor} from './mapping'

document.querySelectorAll<HTMLElement>('[data-icon]').forEach(i=>i.replaceWith(icon(i.dataset.icon!)))
const mode = document.body.dataset.mode as 'check'|'trace'|'compare'|'convert'
const asset = (path:string)=>new URL(path,import.meta.url).href
const release = new URL(import.meta.url).search
const sampleFiles = {check:'coa.csv',trace:'trace-demo.xlsx',compare:'earlier.csv',convert:'vendor.csv'}
const resultTitles = {check:'Check results',trace:'Trace results',compare:'Revision summary',convert:'Data preview'}
const statuses:Record<string,string>={all:'All',conflict:'Conflict',review:'Review',unknown:'Insufficient data',ok:'Consistent'}
let files: (File|null)[]=[], samples=false, worker:Worker|undefined
let id=0, rows: Row[]=[], columns:string[]=[], counts:number[]=[], filter='all', page=0, found:number[]=[]
const pageSize=20, search=get<HTMLInputElement>('search'), dialog=get<HTMLDialogElement>('modal')
const exportButton=get<HTMLButtonElement>('exportBtn')
let groups:number[][]=[], visible:number[][]=[]
let mappingLocked=false, exporting=false
function exportState() {
  exportButton.disabled=mappingLocked||exporting||(mode==='compare' && !found.length)
}
const filtered=get<HTMLInputElement>('onlyFiltered')
const mapper=mode==='convert'?mappingEditor(get('mapping'),settings=>{
  menu(false)
  get('error').hidden=true
  worker?.postMessage({kind:'remap',mode,files,id,...settings})
},blocked=>{mappingLocked=blocked;exportState()}):null
const sampleName=(i:number)=>mode==='trace' && files.length===2
  ?(i?'trace-coas.csv':'trace-receipts.csv')
  :i?'later.csv':sampleFiles[mode]
const plural=(n:number, label:string)=>n.toLocaleString('en')+' '+label+(n===1?'':'s')
function modal(title:string, ...body:HTMLElement[]) {
  get('modalTitle').textContent=title
  get('modalBody').replaceChildren(...body)
  if (!dialog.open) dialog.showModal()
}
get('close').onclick=()=>dialog.close()
get('privacy').onclick=()=>modal('Local processing',
  node('p','Files are read in this browser tab. No account, analytics or document upload is required. The Python engine and examples load from this site.'),
  node('p','Use Clear or close this tab to discard the working copy. Exported files stay on your device. Only open documents you trust.'),
  node('p','For a fully offline workflow, run the Python package on your own computer.'))
function message(error:string) {
  get('loading').hidden=true
  document.querySelectorAll('.summary small').forEach(el=>{if(el.textContent==='Reading file…')el.textContent='Check file format'})
  get('error').textContent=error
  get('error').hidden=false
  exportState()
}
function reset() {
  id++
  worker?.terminate()
  worker=undefined
  mapper?.clear()
  mappingLocked=false;exporting=false
  groups=[];visible=[]
  if(filtered)filtered.checked=false
  counts=[]; rows=[]; columns=[]; found=[]; page=0; search.value=''; filter='all'
  for(const name of ['results','loading','error','empty']) get(name).hidden=true
  for(const name of ['rows','theads','modalBody','error','filters','total','reviewNote']) get(name).replaceChildren()
  menu(false)
  exportState()
}
async function openSample(paired=false) {
  reset()
  const job=id
  files=mode==='compare' || paired?[null,null]:[null]
  samples=true
  inputs()
  get('loading').hidden=false
  try {
    const fixture=await Promise.all(files.map(async(_,i)=>{
      const name=sampleName(i)
      const response=await fetch(asset('examples/'+name))
      if (!response.ok) throw Error()
      return new File([await response.blob()], name)
    }))
    if(id!==job) return
    files=fixture
    run()
  } catch {if (job===id) message('Could not open the sample. Try again or select a local file.')}
}
// Keep bookmarked v0.2.0 links, but let the canonical document own its title and copy.
function followLegacyLink() {
  const hash=location.hash.slice(1)
  const target=Array.from(document.querySelectorAll<HTMLAnchorElement>('#tools a'))
    .find(link=>link.dataset.tool===hash)
  if (!target || hash===mode) return false
  location.replace(target.href)
  return true
}
function start() {
  if(followLegacyLink())return
  get('resultTitle').textContent=resultTitles[mode]
  get('results').classList.toggle('preview',mode==='convert')
  get('traceOptions').hidden=mode!=='trace'
  search.placeholder=mode==='trace'?'Lot, PO or COA ID':mode==='convert'?'Search records':mode==='compare'?'Report, lot or field':'Search results'
  openSample()
}
function traceMode(paired:boolean) {
  if(mode!=='trace' || paired===(files.length===2))return
  if(samples)return openSample(paired)
  // Never pair a user's file with demo data or reuse a COA from an earlier review.
  const receipt=files.length===1 && counts.length!==1?null:files[0]
  files=paired?[receipt,null]:[receipt]
  samples=false
  run()
}
get('oneFile').onclick=()=>traceMode(false)
get('twoFiles').onclick=()=>traceMode(true)
function choose(i:number, file:File|null) {
  if(samples)files=files.map(()=>null)
  files[i]=file
  samples=false
  run()
}
function inputs() {
  const paired=mode==='trace' && files.length===2
  if(mode==='trace'){
    get('oneFile').setAttribute('aria-pressed',String(!paired))
    get('twoFiles').setAttribute('aria-pressed',String(paired))
    get('traceHelp').textContent=paired?'Choose a receipt table with issuer and coa_id, then the COA table.':'Use a receipt table or an Excel workbook with Receipts and COAs sheets.'
  }
  get('sampleArea').hidden=files.some(Boolean)
  get('inputs').replaceChildren(...files.map((file,i)=>{
    const container=node('div','', 'inputRow'+(file?' selected':''))
    const input=node('input')
    input.hidden=true
    input.type='file'
    input.accept='.csv,.tsv,.xlsx,.json'
    input.onchange=()=>{if(input.files?.length)choose(i,input.files[0])}
    const name=mode==='compare'?(i?'Later file':'Earlier file'):paired?(i?'COA file':'Receipt file'):'Input file'
    const browse=button(name,()=>input.click(),'drop')
    const copy=node('div')
    const first=node('div',paired?name+' · ':'')
    first.append(node('strong','Browse'),' or drop a file here')
    copy.append(first,node('small','Processed locally on this device'))
    browse.append(icon('upload'),copy)
    container.append(input,browse)
    const target=mode==='compare'&&file?container:browse
    container.ondragover=e=>{e.preventDefault();target.classList.add('over')}
    container.ondragleave=()=>target.classList.remove('over')
    container.ondrop=e=>{
      e.preventDefault();target.classList.remove('over')
      if (e.dataTransfer?.files.length!==1) return message('Drop one file at a time.')
      choose(i,e.dataTransfer.files[0])
    }
    if(mode==='compare'){
      const head=node('div','','versionHead')
      head.append(node('strong',name))
      if(file){
        const replace=button('Replace '+name.toLowerCase(),()=>input.click())
        replace.textContent='Replace'
        head.append(replace)
      }
      container.prepend(head)
      browse.hidden=!!file
    }
    if(file){
      const info=node('div','','file')
      const kind=node('div','','fileGlyph')
      kind.append(icon('file'))
      const filename=node('div',file.name,'filename')
      filename.title=file.name
      if(samples)filename.append(node('span','Sample','sample'))
      const summary=node('div','','summary')
      let caption=files.every(Boolean)?'Reading file…':'Waiting for second file'
      if(counts.length){
        const count=mode==='trace'?plural(counts[i],i?'COA row':'receipt row'):plural(counts[i],'record')
        caption=mode==='trace' && !paired && counts.length===2
          ?count+' · '+plural(counts[1],'COA row')
          :count+(samples?' · Fictional data':' · Local file')
      }
      summary.append(filename,node('small',caption))
      info.append(kind,summary)
      if(samples){
        const link=node('a','','iconButton')
        link.href=asset('examples/'+file.name);link.download=file.name;link.title='Download sample'
        link.setAttribute('aria-label','Download sample '+file.name);link.append(icon('download'))
        info.append(link)
      }
      const clear=button('Clear '+name.toLowerCase(),()=>choose(i,null),'iconButton')
      clear.append(icon('close'))
      info.append(clear)
      container.append(info)
    }
    return container
  }))
  if(mode==='compare'){
    const swap=button('Swap earlier and later files',()=>{
      files.reverse()
      run()
    },'swapFiles')
    swap.append(icon('convert'))
    swap.disabled=files.some(f=>!f)
    get('inputs').firstElementChild!.after(swap)
  }
}
function run() {
  reset()
  inputs()
  if(files.some(f=>!f)){
    get('empty').hidden=false
    get('empty').querySelector('p')!.textContent=mode==='compare'?'Choose both files to start the comparison.':files.length===2?'Choose both files to trace your receipts.':'Choose a file or try the sample data.'
    const dl=get<HTMLAnchorElement>('template')
    dl.href=asset('examples/'+sampleName(0))
    dl.textContent=mode==='trace' && files.length===2?'Download sample receipts':'Download sample'
    return
  }
  if(files.some(f=>f!.size>5*1024*1024))return message('A file exceeds 5 MiB. Split it into smaller files.')
  get('loading').hidden=false
  worker=new Worker(asset('worker.js')+release,{type:'module'})
  worker.onerror=()=>message('The local engine could not start. Reload this page from a web server and enable WebAssembly.')
  worker.onmessage=({data})=>{
    if(data.kind==='fatal')return message('The local engine could not load. Reload this page to try again.')
    if(data.id!==id)return
    get('loading').hidden=true
    if(data.kind==='export'){exporting=false;exportState()}
    if(data.error && data.kind==='remap')return mapper?.failed(data.error)
    if(data.error)return message(data.error)
    if(data.kind==='export'){
      const link=node('a')
      link.href=URL.createObjectURL(new Blob([data.bytes],{type:'application/octet-stream'}))
      link.download='peptide-'+mode+'.'+data.fmt
      link.click()
      setTimeout(()=>URL.revokeObjectURL(link.href),10000)
    } else if(data.kind==='detail' && mode==='compare'){
      modal('Record comparison',...comparisonDetails(rows[data.index],data))
    } else if(data.kind==='detail' && mode==='trace'){
      const trail=node('dl','','trail')
      const lot=(label:string,value?:string)=>trail.append(node('dt',label),node('dd',value||'Missing'))
      lot('Label',data.record.label_lot)
      lot('Receipt COA',data.record.coa_lot)
      lot('Packing list',data.record.packing_list_lot)
      if(data.record.independent_lot || data.record.independent_report_id)lot('Independent report',data.record.independent_lot)
      if(data.report)lot('Linked COA',data.report.lot_id)
      const sections:HTMLElement[]=[node('p',data.finding,'traceFinding'),trail]
      const evidence=(label:string,record:Row,source:string,line:number)=>{
        const section=node('details'), fields=node('dl')
        for(const [key,value] of Object.entries(record))fields.append(node('dt',key.replaceAll('_',' ')),node('dd',value||'—'))
        const title=node('summary',label)
        title.append(node('small',source+' · Row '+line))
        section.append(title,fields)
        sections.push(section)
      }
      evidence('Receipt',data.record,data.source,data.line)
      if(data.report)evidence('Linked COA',data.report,data.reportSource,data.reportLine)
      modal('Batch trace',...sections)
    } else if(data.kind==='detail'){
      const dl=node('dl')
      for(const [key,value] of Object.entries(data.record as Row))
        dl.append(node('dt',key),node('dd',value||'—'))
      modal('Normalized record',dl)
    } else {
      counts=data.counts;rows=data.rows;columns=data.columns
      groups=mode==='compare'?groupComparisons(rows):rows.map((_,i)=>[i])
      if(mapper){
        mapper.render(data)
        search.value=''
      }
      inputs()
      get('demoNotice').hidden=!samples || mode==='convert'
      const note=get('reviewNote')
      const incomparable=rows.filter(r=>r.code==='NOT_COMPARABLE').length
      note.hidden=true
      if(mode==='check' && incomparable){
        note.textContent=plural(incomparable,'result')+' could not be compared automatically. “Insufficient data” does not indicate a failed test. Review the original wording, units and method.'
        note.hidden=false
      } else if(mode==='compare'){
        note.textContent='A row in only one file may reflect an export filter. Open a record to review the source and match.'
        note.hidden=false
      } else if(mode==='convert'){
        note.textContent='Use Excel or JSON to keep leading zeros. In CSV or TSV, import identifiers as text.'
        note.hidden=false
      } else if(mode==='trace' && counts.length===2){
        note.textContent=rows.some(r=>r.code==='MISSING_IDENTITY')
          ?'To link a receipt, enter the report issuer and COA ID. The supplier may differ from the issuer.'
          :'Linked means the issuer and report number match. Check lot numbers separately.'
        note.hidden=false
      }
      get('results').hidden=false
      if(mode==='trace' && counts.length===2){
        const linked=new Set(rows.filter(r=>r.report_source).map(r=>r.row)).size
        get('total').textContent=linked+' of '+counts[0]+' linked'
      } else if(mode==='compare'){
        const pairs=new Set(rows.filter(r=>r.match_basis).map(r=>r.row)).size
        get('total').textContent=plural(pairs,'matched pair')
      } else {
        get('total').textContent=mode==='convert'?plural(columns.length,'column'):plural(rows.length,'finding')
      }
      showFilters()
      update()
    }
  }
  worker.postMessage({kind:'run',mode,files,id})
}
function labelFor(key:string){
  return mode==='compare'?comparisonFilters[key]:statuses[key]
}
function showFilters() {
  const control=get('filters')
  control.hidden=mode==='convert'
  if(control.hidden)return
  const compare=mode==='compare'
  control.setAttribute('aria-label',compare?'Filter by change':'Filter by status')
  const buttons=Object.keys(compare?comparisonFilters:statuses).map(key=>{
    const label=labelFor(key)
    const count=key==='all'?groups.length:groups.filter(ids=>ids.some(i=>category(rows[i])===key)).length
    const b=button(label,()=>{filter=key;showFilters();update()},'pill '+(compare?tones[key]||key:key))
    b.dataset.filter=key
    b.setAttribute('aria-pressed',String(filter===key))
    if(key!=='all')b.append(node('i'))
    b.append(label,node('span',String(count)))
    return b
  })
  control.replaceChildren(...buttons)
}
function category(row:Row) {
  return mode==='compare'?row.change_type:row.severity
}
function update() {
  const term=search.value.trim().toLowerCase()
  found=[]
  visible=filter==='all'?groups:groups.map(ids=>ids.filter(i=>category(rows[i])===filter))
  visible.forEach((ids,i)=>{
    if(!ids.length)return
    if(!term||ids.some(index=>Object.values(rows[index]).some(v=>String(v).toLowerCase().includes(term))))found.push(i)
  })
  if(filtered){
    const count=found.reduce((sum,i)=>sum+visible[i].length,0)
    filtered.checked=false
    filtered.disabled=count===0||count===rows.length
    get('filterLabel').textContent='Filtered only ('+count+' of '+rows.length+')'
    filtered.onchange=()=>get('scopeLabel').textContent=filtered.checked?'Export filtered findings':'Export all findings'
    get('scopeLabel').textContent='Export all findings'
    if(!count)menu(false)
    exportState()
  }
  page=0
  render()
}
function render() {
  get('rows').closest('.tableWrap')!.scrollTop=0
  const preview=mode==='convert'
  const heads=preview?['Row', ...columns]:mode==='compare'
    ?['Status','Report / lot','Field','Earlier','Later']:mode==='trace'
    ?['Status','Lot / receipt','COA reference','Finding']:['Status','Lot / source','Field','Finding']
  const tr=node('tr')
  heads.forEach(label=>tr.append(node('th',label)))
  tr.append(node('th',''))
  get('theads').replaceChildren(tr)
  const start=page*pageSize, end=Math.min(start+pageSize,found.length)
  const body=get('rows')
  body.replaceChildren()
  for(const group of found.slice(start,end)){
    const ids=visible[group],index=ids[0]
    const row=rows[index],line=node('tr')
    if(preview){
      line.append(node('td',String(row._row)))
      columns.forEach(c=>line.append(node('td',Object.hasOwn(row,c)?row[c]:'')))
    } else if(mode==='compare'){
      comparisonRow(line,ids.map(i=>rows[i]),samples)
    } else {
      const status=node('td')
      const tag=node('span',labelFor(row.severity),'status '+row.severity)
      tag.prepend(icon(row.severity))
      status.append(tag)
      const ref=node('td',row.reference||'—','reference')
      const field=node('td',row.field.replaceAll('_',' ')||'—','field')
      if(mode==='trace'){
        ref.append(node('small',[row.receipt_id,row.purchase_order].filter(Boolean).join(' · ') || row.source+' · Row '+row.row))
        field.textContent=row.coa_id||'No COA ID'
        field.append(node('small',row.report_source?'Report lot '+(row.report_lot||'—'):counts.length===2?'No unique link':'Receipt only'))
      } else {
        ref.append(node('small',row.source+' · Row '+row.row))
      }
      line.append(status,ref,field,node('td',(samples?'Fictional example · ':'')+row.message,'finding'))
    }
    const last=node('td')
    const more=button('View record '+(group+1),()=>worker?.postMessage({id,kind:'detail',index}),'iconButton')
    more.append(icon('right'))
    last.append(more);line.append(last)
    line.onclick=e=>{if(!(e.target as HTMLElement).closest('button')&&!window.getSelection()?.toString())more.click()}
    body.append(line)
  }
  if(!found.length){
    const line=node('tr'), td=node('td','No matching results.','noRows')
    td.colSpan=heads.length+1
    line.append(td);body.append(line)
  }
  get('range').textContent=found.length?(start+1)+'–'+end+' of '+found.length+' '+(preview||mode==='compare'?'records':'findings'):'0 results'
  const pages=Math.ceil(found.length/pageSize)
  get('page').textContent=(page+1)+' / '+Math.max(1,pages)
  get<HTMLButtonElement>('prev').disabled=page===0
  get<HTMLButtonElement>('next').disabled=page+1>=pages
}
function menu(show:boolean){
  exportButton.setAttribute('aria-expanded',String(show))
  get('menu').hidden=!show
}
get('prev').onclick=()=>{page--;render()}
get('next').onclick=()=>{page++;render()}
search.oninput=update
exportButton.onclick=()=>menu(get('menu').hidden)
document.addEventListener('click',e=>{if(!(e.target as Element).closest('.export'))menu(false)})
document.addEventListener('keydown',e=>{if(e.key==='Escape')menu(false)})
document.querySelectorAll<HTMLElement>('[data-fmt]').forEach(b=>b.onclick=()=>{
  menu(false)
  get('error').hidden=true
  if(exportButton.disabled)return
  exporting=true;exportState()
  const indices=filtered?.checked?found.flatMap(i=>visible[i]).sort((a,b)=>a-b):null
  worker?.postMessage({kind:'export',fmt:b.dataset.fmt,id,indices})
})
get('try').onclick=()=>openSample(mode==='trace' && files.length===2)
window.addEventListener('hashchange',followLegacyLink)
start()

if ('serviceWorker' in navigator) {
  navigator.serviceWorker.register(asset('sw.js')).catch(() => {
    // The static app still works online when offline caching is unavailable.
  })
}
