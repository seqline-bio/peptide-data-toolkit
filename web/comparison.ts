import {icon, node, type Row} from './ui'

export const comparisonFilters:Record<string,string> = {
  all:'All', changed:'Changed', earlier_only:'Earlier only', later_only:'Later only',
  unresolved:'Unresolved', unchanged:'Unchanged'
}
export const tones:Record<string,string> = {
  changed:'review', earlier_only:'earlier', later_only:'later', unresolved:'unknown', unchanged:'ok'
}

// A report may contain several source rows for different tests. Only group
// observations from the same source row, never just by report ID or lot.
export function groupComparisons(rows:Row[]) {
  const grouped = new Map<string,number[]>()
  rows.forEach((r,i)=>{
    const key = r.side + '/' + r.row
    const group=grouped.get(key)
    if(group)group.push(i)
    else grouped.set(key,[i])
  })
  return [...grouped.values()]
}

function fieldName(r:Row) {
  const field=r.field.replace(/^report_tests\[\d+\]\./,'').replaceAll('_',' ')
  if(r.code==='TEST_ADDED')return 'Test added'
  if(r.code==='TEST_REMOVED')return 'Test removed'
  return field.charAt(0).toUpperCase()+field.slice(1)
}

function difference(r:Row) {
  const grid=node('div','','difference')
  const field=node('span',fieldName(r),'changeField')
  if(r.field.startsWith('report_tests[')&&r.test_item)field.append(node('small',r.test_item))
  const earlier=node('span',r.before_value||'Empty','was')
  const later=node('span',r.after_value||'Empty','now')
  earlier.setAttribute('aria-label','Earlier '+earlier.textContent)
  later.setAttribute('aria-label','Later '+later.textContent)
  grid.append(field,earlier,later)
  return grid
}

function origin(r:Row) {
  if(r.previous_source)return r.previous_source+' · Row '+r.previous_row+' → '+r.source+' · Row '+r.row
  return r.source+' · Row '+r.row
}

export function comparisonRow(line:HTMLTableRowElement, items:Row[], sample:boolean) {
  const r=items.find(f=>f.change_type==='changed')||items[0], kind=r.change_type
  const pending=items.filter(f=>f.change_type==='unresolved')
  const changed=items.filter(f=>f.change_type==='changed')
  const conflict=items.some(f=>f.severity==='conflict')
  const tone=conflict?'conflict':tones[kind]
  const status=node('td')
  const label=node('span',conflict?'ID conflict':comparisonFilters[kind],'status '+tone)
  label.prepend(icon(tone==='earlier'||tone==='later'?'file':tone))
  status.append(label)
  if(kind==='changed'&&pending.length){
    const unresolved=node('span','Unresolved','status unknown')
    unresolved.prepend(icon('unknown'))
    status.append(unresolved)
  }
  const ref=node('td',r.after_report||r.before_report||'No report ID','reference')
  ref.append(node('small',[r.product,r.after_lot||r.before_lot].filter(Boolean).join(' · ')))
  if(r.test_item && !r.field.startsWith('report_tests['))ref.append(node('small',r.test_item))
  const content=node('td','','comparisonValues')
  content.colSpan=3
  if(kind==='changed'){
    for(const item of changed.slice(0,3))content.append(difference(item))
    if(changed.length>3)content.append(node('small','+ '+(changed.length-3)+' more in record details'))
    if(pending.length)content.append(node('small',pending[0].message))
  }else{
    const text:Record<string,string>={
      earlier_only:'No corresponding record in the later file.',
      later_only:'No corresponding record in the earlier file.',
      unchanged:'No field changes detected.'
    }
    content.append(node('span',text[kind]||r.message))
    if(items.length>1)content.append(node('small','+ '+(items.length-1)+' more in record details'))
  }
  // Include the exact source files for screen readers, with the full trail
  // also visible in the detail dialog.
  const trail=origin(r)
  ref.title=trail
  ref.append(node('small',(sample?'Fictional example · ':'')+trail,'visuallyHidden'))
  line.append(status,ref,content)
}

type Detail = {record:Row, before:Row|null, changes:Row[]}
export function comparisonDetails(entry:Row, data:Detail) {
  const content:HTMLElement[]=[]
  const matched=Boolean(data.before)
  const heading = entry.match_basis==='report'?'Matched by issuer and report number':
    entry.match_basis==='lot'?'Matched by issuer, product and lot':
    (entry.side==='earlier'?'Earlier':'Later')+' file · No unique match'
  const context=node('div',heading,'matchTrail')
  if(matched && data.record.test_item)context.append(' · '+data.record.test_item)
  context.append(node('small',origin(entry)))
  content.push(context)
  const changed=new Set<string>()
  for(const item of data.changes){
    if(item.change_type==='changed'){
      changed.add(item.field)
      if(item.field.startsWith('report_tests['))content.push(difference(item))
      if(item.code==='IDENTITY_CHANGED'||item.code==='SOURCE_CHANGED')
        content.push(node('p',item.message,'comparisonWarning'))
    }else if(item.change_type==='unresolved'){
      content.push(node('p',item.message,'comparisonWarning'))
    }else if(item.change_type==='unchanged'){
      content.push(node('p','No field changes detected. Check the stated limits separately.'))
    }
  }
  const dl=node('dl','',matched?'diff':'')
  if(matched)dl.append(node('dt','Field'),node('dt','Earlier'),node('dt','Later'))
  const keys = new Set([...Object.keys(data.record),...Object.keys(data.before||{})])
  // Only emphasize actual findings. Raw string comparisons would flag a
  // reordered test table or suggest a result with an unknown method was checked.
  for(const key of [...keys].sort((a,b)=>Number(changed.has(b))-Number(changed.has(a)))){
    dl.append(node('dt',key.replaceAll('_',' ')))
    const cls=changed.has(key)?'changed':''
    const value=(row:Row)=>Object.hasOwn(row,key)?row[key]||'Empty':'—'
    if(data.before)dl.append(node('dd',value(data.before),cls))
    dl.append(node('dd',value(data.record),cls))
  }
  content.push(dl)
  return content
}
