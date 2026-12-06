// The Stats service. Every call carries the data again: nothing is kept on the server (K5).
async function call(path, body) {
  let r
  try {
    r = await fetch(path, body === undefined ? {} : {
      method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body),
    })
  } catch {
    throw new Error('Pill-ot Stats cannot be reached. Check the connection and reload the page.')
  }
  let j = null
  try { j = await r.json() } catch { /* not JSON: a proxy or network page */ }
  if (!r.ok) throw new Error(j?.error || `The service answered ${r.status}. Please try again.`)
  return j
}

export const methods = () => call('/api/methods')
export const example = (m, variant) => call(`/api/example/${m}${variant ? `?variant=${encodeURIComponent(variant)}` : ''}`)
export const card = (m, data) => call(`/api/card/${m}`, data)
export const run = (m, body) => call(`/api/run/${m}`, body)

// A file -> what the service reads: text as is, Excel as base64.
export async function readFile(file) {
  if (/\.(xlsx|xlsm)$/i.test(file.name)) {
    const buf = new Uint8Array(await file.arrayBuffer())
    let s = ''
    for (let i = 0; i < buf.length; i += 0x8000) s += String.fromCharCode(...buf.subarray(i, i + 0x8000))
    return { data_b64: btoa(s), filename: file.name }
  }
  return { data: await file.text(), filename: file.name }
}

// The PSG panel (S6). POST: the product a user looks at never goes into a URL.
export const psgList = () => call('/api/psg/list')
export const psgFacts = (key, method) => call('/api/psg/facts', { key, method })
export const psgTests = (key) => call('/api/catalogue/psg', { key })
