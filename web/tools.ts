export function num(x:number|null){return x==null?'—':x.toLocaleString('zh-CN')}
export async function request(path:string,options?:RequestInit){
  const r=await fetch(path,options)
  if(!r.ok){
    const msg=(await r.json().catch(()=>({}))).detail
    throw new Error(typeof msg==='string'?msg:'输入格式不符合要求，请检查长度或特殊字符')
  }
  return r.json()
}
const patterns=new Map<string,RegExp[]>()
export function setupTerms(aliases:Record<string,string>){
  patterns.clear()
  for(const [alias,name] of Object.entries(aliases)){
    const term=alias.replace(/[.*+?^$()|[\]\\]/g,'\\$&')
    const pattern=/^[\x00-\x7f]+$/.test(alias)?'(?<![a-z0-9_])'+term+'(?![a-z0-9_])':term
    patterns.set(name,[...patterns.get(name)||[],new RegExp(pattern,'i')])
  }
}
export function has(text:string,name:string){return !!patterns.get(name)?.some(re=>re.test(text))}
