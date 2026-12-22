import {reactive} from 'vue'
import {request} from './tools'

export interface Profile {resume:string;target:string;city:string;kind:string}
interface Entry {job_id:string;title:string;company:string;stage:string;note:string;updated_at:string;events:{stage:string;created_at:string}[]}
interface Member {owner:boolean;user:string|null;profile:Profile|null;jobs:Entry[];reports:{id:number;query:string;created_at:string}[]}
export const me=reactive<Member>({owner:false,user:null,profile:null,jobs:[],reports:[]})
export const legacy:string[]=JSON.parse(localStorage.getItem('cl-favs')||'[]')
export async function sync(){
  Object.assign(me,await request('/api/me'))
}
export async function action(path:string,data?:unknown,method='POST'){
  const body=data instanceof FormData?data:JSON.stringify(data)
  return request('/api/me/'+path,{method,headers:{'X-CareerLens':'1',...(typeof body==='string'?{'Content-Type':'application/json'}:{})},body})
}
export async function track(job_id:string,stage='收藏',note=''){
  await action('track',{job_id,stage,note})
  await sync()
}
export async function remove(id:string){
  if(!confirm('确认从收藏和投递记录中删除此岗位？相关备注和进度也会删除。'))return
  await action('track?id='+encodeURIComponent(id),undefined,'DELETE')
  await sync()
}

