// The only loads are version-pinned runtime files from this site's own origin.
const release = new URL(self.location.href).search
const base = new URL('./runtime/', self.location.href).href
async function initialize() {
  const { loadPyodide } = await import(base + 'pyodide.mjs')
  const [py, lib, bridge] = await Promise.all([
    loadPyodide({indexURL: base, packageCacheDir: base}),
    fetch('./toolkit.zip'+release).then(r => r.arrayBuffer()),
    fetch('./bridge.py'+release).then(r => r.text())
  ])
  py.unpackArchive(new Uint8Array(lib), 'zip', {extractDir: '/home/pyodide'})
  py.runPython(bridge)
  return py
}
const engine = initialize()
engine.catch(reason => self.postMessage({kind:'fatal', error: String(reason)}))
self.onmessage = async ({data}) => {
  const {kind, id} = data
  try {
    const py = await engine
    if (kind === 'run' || kind === 'remap') {
      const files: File[] = data.files
      const names = files.map(f => f.name)
      const buffers = await Promise.all(files.map(f => f.arrayBuffer()))
      buffers.forEach((buf,i) => py.FS.writeFile('/tmp/input' + i, new Uint8Array(buf)))
      py.globals.set('request_data', JSON.stringify({
        mode:data.mode, inputs:names, initial:kind==='run', mapping:data.mapping, preserve:data.preserve
      }))
      self.postMessage({kind, id, ...JSON.parse(py.runPython('dispatch(request_data)'))})
    } else if (kind === 'detail') {
      py.globals.set('row_number', data.index)
      self.postMessage({kind, id, index:data.index, ...JSON.parse(py.runPython('details(row_number)'))})
    } else if (kind === 'export') {
      py.globals.set('file_format', data.fmt)
      py.globals.set('selection', JSON.stringify(data.indices ?? null))
      py.runPython('export(file_format, selection)')
      const bytes = py.FS.readFile('/tmp/output')
      py.FS.unlink('/tmp/output')
      self.postMessage({kind, id, fmt:data.fmt, bytes})
    }
  } catch (error) {
    const message = String(error).trim().split('\n').pop()?.replace(/^(ValueError|Error): /, '')
    self.postMessage({kind, id, error:message || 'Unable to process this file.'})
  }
}
