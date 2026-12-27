import createClient from 'openapi-fetch'
import type { paths, components } from './schema'
export type Schema = components['schemas']

export const client = createClient<paths>({ baseUrl: '' })
let token = ''
export const setToken = (value: string) => { token = value }
client.use({
  onRequest({request}) {
    if (token) request.headers.set('Authorization', 'Bearer ' + token)
    return request
  },
  onResponse({response}) {
    if (response.status === 402 && token) window.dispatchEvent(new Event('subscription-required'))
    if (response.status === 401 && token) {
      window.dispatchEvent(new Event('session-expired'))
    }
    return response
  },
})
export function unwrap<T>(result: { data?: T; error?: unknown; response: Response }): T {
  if (result.data === undefined || !result.response.ok) {
    const err = result.error as {detail?: unknown} | undefined
    throw new Error(typeof err?.detail === 'string' ? err.detail : 'Ошибка запроса (' + result.response.status + ')')
  }
  return result.data
}

export async function fetchAudio(path:string, signal?:AbortSignal):Promise<Blob>{
  const response=await fetch(path,{headers:{Authorization:'Bearer '+token},signal})
  if(response.status===402)window.dispatchEvent(new Event('subscription-required'))
  if(response.status===401)window.dispatchEvent(new Event('session-expired'))
  if(!response.ok)throw new Error('Озвучка недоступна ('+response.status+')')
  return await response.blob()
}

export async function fetchImage(id:string,signal?:AbortSignal):Promise<Blob>{
  const response=await fetch('/api/v1/images/'+id,{headers:{Authorization:'Bearer '+token},signal})
  if(response.status===402)window.dispatchEvent(new Event('subscription-required'))
  if(response.status===401)window.dispatchEvent(new Event('session-expired'))
  if(!response.ok)throw new Error('Иллюстрация недоступна')
  return await response.blob()
}
export async function transcribeAudio(blob:Blob,signal?:AbortSignal):Promise<string>{
  const response=await fetch('/api/v1/speech/transcribe?request_id='+crypto.randomUUID(),{method:'POST',headers:{Authorization:'Bearer '+token,'Content-Type':blob.type},body:blob,signal})
  if(response.status===402)window.dispatchEvent(new Event('subscription-required'))
  if(response.status===401)window.dispatchEvent(new Event('session-expired'))
  if(!response.ok)throw new Error('Не удалось распознать речь ('+response.status+')')
  return (await response.json()).text
}
