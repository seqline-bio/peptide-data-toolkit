import {button, icon, node} from './ui'

type Field = {original:string, output:string, status:'mapped'|'unchanged'|'custom'|'unrecognized'}
type Settings = {preserve:boolean, mapping?:Record<string,string>}
type Preview = {fields:Field[], preserve:boolean, warning:string}

export function mappingEditor(panel:HTMLElement, send:(opts:Settings)=>void, lock:(busy:boolean)=>void) {
  const modes=node('div','','traceModes')
  modes.setAttribute('role','group')
  modes.setAttribute('aria-label','Column names')
  const standard=button('Standardize',()=>submit({preserve:false}))
  standard.textContent='Standardize'
  const original=button('Keep originals',()=>submit({preserve:true}))
  original.textContent='Keep originals'
  modes.append(standard,original)
  const description=node('span','','mappingSummary')
  const warning=node('p','','mappingWarning')
  warning.setAttribute('role','status')
  const toggle=button('Edit columns',()=>expanded(editor.hidden),'editColumns')
  const bar=node('div','','mappingBar')
  bar.append(modes,description,toggle)
  const editor=node('div','','editor')
  const grid=node('div','','mappingGrid')
  const actions=node('div','','mappingActions')
  const cancel=button('Cancel',()=>expanded(false))
  cancel.textContent='Cancel'
  const apply=button('Apply names',applyNames,'applyMapping')
  apply.textContent='Apply names'
  const error=node('p','','mappingError')
  error.setAttribute('role','alert')
  const note=node('span','Rename columns only. Units stay as supplied.')
  actions.append(note,cancel,apply)
  editor.append(grid,error,actions)
  editor.id='columnEditor'
  toggle.setAttribute('aria-controls',editor.id)
  panel.append(bar,warning,editor)
  let fields:Field[]=[], inputs:HTMLInputElement[]=[], busy=false
  function clear() {
    fields=[];inputs=[];busy=false
    panel.hidden=true
    grid.replaceChildren()
    description.textContent=warning.textContent=error.textContent=''
  }
  function render(data:Preview) {
    busy=false
    fields=data.fields
    panel.hidden=false
    const custom=fields.some(f=>f.status==='custom')
    standard.setAttribute('aria-pressed',String(!data.preserve&&!custom))
    original.setAttribute('aria-pressed',String(data.preserve))
    const renamed=fields.filter(f=>f.original!==f.output).length
    description.textContent=data.preserve?'All original names retained':
      (custom?'Custom · ':'')+renamed+' of '+fields.length+' headers renamed'
    warning.textContent=data.warning
    warning.hidden=!data.warning
    expanded(false)
  }
  function expanded(open:boolean) {
    editor.hidden=!open
    toggle.setAttribute('aria-expanded',String(open))
    toggle.replaceChildren(icon('table'),open?'Close editor':'Edit columns')
    toggle.title=open?'Close editor':'Edit columns'
    toggle.setAttribute('aria-label',toggle.title)
    error.hidden=true
    error.textContent=''
    inputs=[]
    grid.replaceChildren()
    if(open){
      const labels=node('div','','mappingLabels')
      labels.append(node('span','Original header'),node('span','Output header'),node('span','Mapping'))
      grid.append(labels)
      const labelsByStatus={mapped:'Standardized',custom:'Custom',unrecognized:'Unrecognized',unchanged:'Kept'}
      inputs=fields.map(field=>{
        const row=node('div','','mappingRow')
        const label=node('span',field.original,'originalName')
        const input=node('input')
        input.setAttribute('aria-label','Output name for '+field.original)
        // A single-line text input cannot display embedded line breaks.
        // Store that initial display separately so applying another field
        // does not silently rewrite multiline source headers.
        input.value=field.output
        input.defaultValue=input.value
        input.spellcheck=false
        input.autocomplete='off'
        const state=node('span',labelsByStatus[field.status],'mappingState')
        input.oninput=()=>{
          state.textContent=input.value===input.defaultValue?labelsByStatus[field.status]:'Edited'
          error.hidden=true
          refresh()
        }
        row.append(label,input,state)
        grid.append(row)
        return input
      })
      grid.scrollTop=0
    }
    refresh()
  }
  function refresh() {
    const dirty=inputs.some(input=>input.value!==input.defaultValue)
    lock(busy||dirty)
    original.disabled=standard.disabled=busy||dirty
    apply.disabled=busy||!dirty
    toggle.disabled=busy||dirty
    cancel.disabled=busy
    for(const input of inputs)input.disabled=busy
    note.textContent=busy?'Updating preview…':dirty?'Apply or cancel your edits before exporting.':'Rename columns only. Units stay as supplied.'
  }
  function failed(message:string) {
    busy=false
    refresh()
    if(editor.hidden){
      warning.textContent=message
      warning.hidden=false
    }else{
      error.textContent=message
      error.hidden=false
    }
  }
  function applyNames() {
    const entries:[string,string][]=[]
    for(const [i,input] of inputs.entries()){
      const field=fields[i]
      const edited=input.value!==input.defaultValue
      const output=edited?input.value:field.output
      const name=output.trim()
      if(!name||name.startsWith('_')){
        failed('Use a nonempty name without a leading underscore.')
        input.focus()
        return
      }
      // Preserve the remaining literal columns when editing in original mode.
      if(edited||field.status==='custom'||original.getAttribute('aria-pressed')==='true')
        entries.push([field.original,output])
    }
    submit({preserve:false,mapping:Object.fromEntries(entries)})
  }
  function submit(settings:Settings) {
    if(busy)return
    busy=true
    error.hidden=true
    refresh()
    send(settings)
  }
  return {render,failed,clear}
}
