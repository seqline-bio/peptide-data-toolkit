const icons: Record<string,string> = {
 book:'<path d="M12 6c-3-2-6-2-10-1v14c4-1 7-1 10 1 3-2 6-2 10-1V5c-4-1-7-1-10 1v14"/>',
 code:'<path d="m7 6-6 6 6 6m10-12 6 6-6 6M14 3l-4 18"/>',
 lock:'<rect x="5" y="10" width="14" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3m-4 5v2"/>',
 file:'<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zM14 2v6h6M8 12h8M8 16h5"/>',
 check:'<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zM14 2v6h6m-12 6 3 3 5-5"/>',
 trace:'<circle cx="5" cy="6" r="3"/><circle cx="19" cy="18" r="3"/><path d="M8 6h10a3 3 0 0 1 0 6H6a3 3 0 0 0 0 6h10"/>',
 compare:'<rect x="2" y="4" width="8" height="16" rx="2"/><rect x="14" y="4" width="8" height="16" rx="2"/><path d="M6 9v6m12-6v3"/>',
 convert:'<path d="M3 7h17l-4-4M21 17H4l4 4"/>',
 download:'<path d="M12 3v12m-5-5 5 5 5-5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4"/>',
 upload:'<path d="M12 16V3M7 8l5-5 5 5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4"/>',
 search:'<circle cx="10.5" cy="10.5" r="7.5"/><path d="m16 16 5 5"/>',
 close:'<path d="M6 6l12 12M6 18 18 6"/>', chevron:'<path d="m6 9 6 6 6-6"/>',
 external:'<path d="M7 17 18 6M8 6h10v10"/>',right:'<path d="m9 6 6 6-6 6"/>',
 info:'<circle cx="12" cy="12" r="9"/><path d="M12 16v-5m0-3v.1"/>',
 table:'<rect x="2" y="4" width="20" height="16" rx="2"/><path d="M2 10h20m-13 0v10"/>',
 ok:'<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
 conflict:'<circle cx="12" cy="12" r="9"/><path d="M12 8v5m0 3v.1"/>',
 review:'<path d="M10.3 4a2 2 0 0 1 3.4 0l8.1 14a2 2 0 0 1-1.7 3H3.9a2 2 0 0 1-1.7-3zM12 10v4m0 3v.1"/>',
 unknown:'<circle cx="12" cy="12" r="9"/><path d="M9.8 9a2.3 2.3 0 1 1 3.4 2.1c-1 .5-1.2 1-1.2 2m0 3v.1"/>'
}
export function icon(name:string) {
  const el = document.createElementNS('http://www.w3.org/2000/svg','svg')
  el.setAttribute('viewBox','0 0 24 24')
  el.setAttribute('aria-hidden','true')
  el.innerHTML = icons[name] // Only static, bundled icon paths.
  return el
}
export function node<K extends keyof HTMLElementTagNameMap>(tag:K, text='', cls='') {
  const el=document.createElement(tag)
  el.className=cls
  el.textContent=text
  return el
}
export function button(title:string, fn:()=>void, cls='') {
  const b=node('button','',cls)
  b.title=title
  b.setAttribute('aria-label',title)
  b.onclick=fn
  return b
}
export const get = <T extends HTMLElement = HTMLElement>(id:string) => document.getElementById(id) as T
export type Row=Record<string,string>
