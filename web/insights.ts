export interface Criteria {q?:string;alsoCity?:string;alsoSkill?:string;city?:string;kind?:string;degree?:string;role?:string;skill?:string}
export type Row={label:string;n:number}
export interface Overview {
  total:number;employers:number;descriptions:number;classified:number;educated:number
  kinds:Row[];cities:Row[];skills:Row[];roles:Row[];degrees:Row[]
}
export const kinds:Record<string,string>={intern:'实习',campus:'校招',social:'社招'}
export const fieldLabel=(v:string)=>kinds[v]||v
export function exportTable(name:string,table:(string|number)[][]){
  const csv=table.map(row=>row.map(value=>{
    const s=String(value)
    const safe=/^\s*[=+@-]/.test(s)?"'"+s:s
    return '"'+safe.replaceAll('"','""')+'"'
  }).join(',')).join('\r\n')
  const link=document.createElement('a')
  link.href=URL.createObjectURL(new Blob(['\uFEFF'+csv],{type:'text/csv;charset=utf-8'}))
  link.download='职镜-'+name+'.csv'
  link.click()
  setTimeout(()=>URL.revokeObjectURL(link.href),1000)
}

