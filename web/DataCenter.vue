<script setup lang="ts">
import {computed,onMounted,ref,watch} from 'vue'
import {FileUp,History,RefreshCw,FolderSync,CloudDownload,Download,ChevronRight,Database} from 'lucide-vue-next'
import {action} from './member'
import {request,num} from './tools'
import {exportTable,kinds} from './insights'

const props=defineProps<{revision:number}>()
const emit=defineEmits<{updated:[]}>()
type Summary=Record<string,number>
type Problem={row:number;reason:string}
type Release={id:number;parent:number;source:string;observed:string;filename:string;summary:Summary;issues:Problem[];digest:string;imported:string}
type Status={available:string[];feed?:string;id:number;revision:number;observed:string;history:Release[];auto?:string;inbox:string;today:string;events:{at_time:string;action:string;release_id:number;message:string}[]}
type Plan={headers:string[];mapping:Record<string,string>;needs_mapping?:boolean;token?:string;summary?:Summary;issues?:Problem[];examples?:{title:string;company:string;cities:string[];recruit_type:string;action:string}[]}
const fields:Record<string,string>={title:'岗位名称',company:'公司名称',cities:'工作城市',recruit_type:'招聘类型',job_id:'岗位编号',role_category:'岗位类别',education:'学历要求',published_on:'发布日期',apply_end:'截止日期',description:'岗位职责',requirements:'任职要求',job_url:'岗位链接',status:'岗位状态'}
const labels:Record<string,string>={total:'文件记录',added:'新增',updated:'更新',closed:'关闭',duplicate:'重复跳过',invalid:'异常跳过'}
const meta=ref<Status>(),file=ref<File>(),plan=ref<Plan>(),picker=ref<HTMLInputElement>()
const source=ref(''),day=ref(''),dayEdited=ref(false),autoName=ref(''),mapping=ref<Record<string,string>>({})
const msg=ref(''),busy=ref(''),error=ref(false),dirty=ref(false),tab=ref(0),drag=ref(false)
const remote=ref<{filename:string;token:string;summary:Summary}>()
const radarLabels:Record<string,string>={total:'新版可检索',added:'新增可检索',updated:'主要字段变化',closed:'移出检索'}
const latest=computed(()=>meta.value?.history.find(r=>r.id===meta.value?.id))
const date=(t:string)=>new Date(t.slice(0,19).replace(' ','T')+'Z').toLocaleString('zh-CN',{hour12:false})
async function run(title:string,fn:()=>Promise<void>){
 if(busy.value)return
 busy.value=title;msg.value='';error.value=false
 try{await fn()}catch(e){error.value=true;msg.value=e instanceof Error?e.message:String(e)}
 finally{busy.value=''}
}
async function refresh(){
 const data:Status=await request('/api/me/data')
 if(meta.value && meta.value.revision!==data.revision){plan.value=undefined;remote.value=undefined;emit('updated')}
 meta.value=data
 if(!dayEdited.value||!day.value||day.value<data.observed||day.value>data.today)
  day.value=data.today<data.observed?data.observed:data.today
 if(data.auto)autoName.value=data.auto
}
function reload(){run('读取版本记录',refresh)}
onMounted(reload)
watch(()=>props.revision,v=>{if(meta.value&&v!==meta.value.revision)reload()})
function choose(f?:File){
 drag.value=false
 if(!f||busy.value)return
 file.value=f;plan.value=undefined;mapping.value={};msg.value=''
 if(picker.value)picker.value.value=''
}
function preview(){
 run('正在检查表头、重复岗位和日期',async()=>{
  if(!file.value||!source.value.trim())throw Error('请先填写来源名称并选择文件')
  if(file.value.size>12*1024**2)throw Error('文件超过 12 MB，请分批导入')
  const form=new FormData()
  form.append('source',source.value);form.append('observed',day.value)
  form.append('file',file.value);form.append('mapping',JSON.stringify(mapping.value))
  remote.value=undefined
  const result:Plan=await action('data/preview',form)
  plan.value=result;mapping.value={...result.mapping};dirty.value=false
 })
}
function publish(){
 const p=plan.value
 if(!p?.token||dirty.value||!p.summary)return
 const s=p.summary
 if(!confirm('确认发布至本机所有账号？新增 '+s.added+' 条、更新 '+s.updated+' 条、关闭 '+s.closed+' 条。另有 '+s.expiring+' 条到期移出检索，异常和重复行将跳过。'))return
 run('正在生成技能索引和版本记录',async()=>{
  const r=await action('data/commit',{token:p.token})
  file.value=undefined;plan.value=undefined;mapping.value={};dayEdited.value=false
  await refresh();msg.value='已发布 V'+r.id+'，岗位列表和统计已更新。';tab.value=1
 })
}
function restore(id:number){
 if(!meta.value||!confirm('切换至 V'+id+' 将影响本机所有账号，同时暂停自动导入。可再次切回其他版本。'))return
 run('切换数据版本',async()=>{
  await action('data/switch',{id,revision:meta.value?.revision})
  await refresh();msg.value='当前数据已切换至 V'+id+'。'
 })
}
function fetchRadar(){
 if(!confirm('将从 GitHub 下载最新 Job Radar 数据并在本机建立索引。可能需要几分钟。确认继续？'))return
 run('正在检查发布清单、下载文件并构建索引，请保持页面打开…',async()=>{
  const r=await action('data/radar-fetch',{})
  await refresh()
  msg.value=r.filename===meta.value?.feed?'当前已使用该快照':'快照已就绪，比较后可决定是否发布。'
 })
}
function compareRadar(filename:string){
 run('正在比对可搜索岗位与当前版本',async()=>{
  plan.value=undefined
  remote.value=undefined
  remote.value=await action('data/radar-preview',{filename})
 })
}
function publishRadar(){
 const r=remote.value
 if(!r||!confirm('确认切换 Job Radar 数据？此操作会影响所有本机账号的岗位检索，版本历史可恢复。'))return
 run('更新岗位数据',async()=>{
  const v=await action('data/commit',{token:r.token})
  await refresh();tab.value=1;msg.value='已发布 V'+v.id+'，本机导入的岗位继续保留。'
 })
}
function configure(enable:boolean){
 if(enable&&!confirm('启用后会定期读取专用文件夹的现有文件和新文件，并自动发布至所有本机账号。请确保该文件夹中只有授权岗位数据。'))return
 run('正在保存自动导入设置',async()=>{
  await action('data/auto',{source:enable?autoName.value:''},'PUT')
  await refresh();msg.value=enable?'已开启自动导入':'已暂停自动导入'
 })
}
function scan(){
 run('正在检查收件箱',async()=>{
  const r=await action('data/scan')
  await refresh();msg.value='本次处理 '+r.processed+' 个文件，具体结果见下方日志。'
 })
}
function downloadIssues(items:Problem[]){
 exportTable('检查结果',[['文件记录序号','原因'],...items.map(r=>[r.row,r.reason])])
}
</script>
<template>
<div class="update-center stack">
 <div class="card stack version-bar">
  <div class="row">
   <h2><Database :size="21"/> 数据更新</h2>
   <button class="link" :disabled="!!busy" @click="reload"><RefreshCw :size="15"/> 刷新状态</button>
  </div>
  <div v-if="meta" class="row">
   <span class="current">V{{meta.id}}　{{latest?.source}}</span>
   <p>观测日　{{meta.observed}}</p>
   <p>已保留 {{meta.history.length}} 个版本</p>
   <p>自动导入　<strong>{{meta.auto?'已启用':'已关闭'}}</strong></p>
  </div>
  <div class="segments">
   <button v-for="(item,i) in ['导入岗位','版本历史','自动导入','在线快照']" :key="item" :disabled="!!busy" :aria-pressed="tab===i" @click="tab=i;msg=''">
    <component :is="[FileUp,History,FolderSync,CloudDownload][i]" :size="16"/>{{item}}
   </button>
  </div>
 </div>
 <div v-if="busy||msg" role="status" class="message" :class="{failed:error}">{{busy||msg}}</div>
 <template v-if="meta">
 <div class="import-grid" v-if="tab===0">
  <div class="card stack form">
   <div class="row"><h3>选择数据文件</h3><button class="link" @click="exportTable('岗位导入模板',[Object.values(fields)])"><Download :size="16"/>下载模板</button></div>
   <div class="field-grid">
    <label>来源名称<input v-model.trim="source" maxlength="60" placeholder="例如 校园就业中心" :disabled="!!busy" @input="dirty=true"/></label>
    <label>观测日期<input type="date" v-model="day" :min="meta.observed" :max="meta.today<meta.observed?meta.observed:meta.today" :disabled="!!busy" @input="dirty=true;dayEdited=true"/></label>
   </div>
   <button class="drop" :class="{drag}" :disabled="!!busy" @dragover.prevent="drag=true" @dragleave="drag=false" @drop.prevent="choose($event.dataTransfer?.files[0])" @click="picker?.click()">
    <FileUp :size="30"/><strong>{{file?.name||'选择或拖入岗位文件'}}</strong>
    <span>CSV、XLSX、JSON、JSONL · 12 MB 以内</span>
   </button>
   <input ref="picker" type="file" hidden accept=".csv,.xlsx,.json,.jsonl" aria-label="岗位文件" @change="choose(($event.target as HTMLInputElement).files?.[0])"/>
   <details v-if="plan" :open="!!plan.needs_mapping">
    <summary>检查字段映射 · 星号为必填</summary>
    <div class="field-grid mapping">
     <label v-for="(name,k,i) in fields">{{name}}{{i<4?' *':''}}
      <select v-model="mapping[k]" :disabled="!!busy" @change="dirty=true">
       <option value="">未映射</option><option v-for="col in plan.headers">{{col}}</option>
      </select>
     </label>
    </div>
   </details>
   <button class="solid" :disabled="!!busy||!file||!source||!day" @click="preview">{{plan?'重新校验':'校验并预览'}} <ChevronRight :size="16"/></button>
   <p>预览不会写入岗位。只导入有使用权限的招聘信息，不要上传简历或私人联系方式。</p>
  </div>
  <div class="card stack">
   <h3>导入前核对</h3>
   <template v-if="!plan">
    <div v-for="(line,i) in ['岗位名称、公司名称、工作城市、招聘类型为必填。城市可用逗号分隔，类型支持实习、校招、社招。','同来源请沿用岗位编号。更新会整条替换，请保留需要的正文、链接和日期。','文件没有列出的岗位会保留。需要下架时，请填入原编号和必填字段，并将岗位状态填为关闭。','新版本对本机全部账号可见。原始岗位库保持只读，个人资料独立保存。']" class="tip"><b>{{i+1}}</b><p>{{line}}</p></div>
   </template>
   <p v-else-if="dirty">文件信息或映射有变动，请重新校验。</p>
   <p v-else-if="plan.needs_mapping">必填列未识别完整，请选择原文件中对应的列并重新校验。</p>
   <template v-else-if="plan.summary">
    <div class="summary-grid"><div v-for="(label,k) in labels"><p>{{label}}</p><b>{{num(plan.summary[k])}}</b></div></div>
    <p>观测日变更会使 {{plan.summary.expiring}} 个已有岗位到期。无正文的新增或更新记录有 {{plan.summary.without_text}} 条。</p>
    <details v-if="plan.issues?.length">
     <summary>查看跳过原因（前 100 条）</summary>
     <button class="link" @click="downloadIssues(plan.issues)">导出检查结果</button>
     <p v-for="r in plan.issues">第 {{r.row}} 行 · {{r.reason}}</p>
    </details>
    <div v-for="j in plan.examples" class="example"><strong>{{labels[j.action]}}　{{j.title}}</strong><p>{{j.company}} · {{j.cities.join(' / ')}} · {{kinds[j.recruit_type]}}</p></div>
    <button v-if="plan.token" class="solid" :disabled="!!busy" @click="publish">确认发布</button>
    <p v-else>没有可以发布的变更。</p>
   </template>
  </div>
 </div>
 <div v-else-if="tab===1" class="card stack">
  <div class="row"><h3>保留的版本</h3><p>切换版本会同时暂停自动导入</p></div>
  <section class="release" v-for="r in meta.history" :key="r.id">
   <div class="row"><strong>V{{r.id}}　{{r.source}}</strong><span v-if="r.id===meta.id" class="current">当前版本</span>
   <button v-else class="outline" :disabled="!!busy" @click="restore(r.id)">切换至 V{{r.id}}</button></div>
   <p>观测日 {{r.observed}} · {{r.filename}} <template v-if="r.id"> · 基于 V{{r.parent}} · {{date(r.imported)}} 导入</template></p>
   <div v-if="r.id" class="timeline"><span v-for="(label,k) in (r.source==='Job Radar'?radarLabels:labels)">{{label}} {{num(r.summary[k])}}</span><span>到期 {{r.summary.expiring}}</span></div>
   <details v-if="r.id"><summary>文件校验与跳过记录</summary><p>SHA-256　{{r.digest}}</p><p v-for="x in r.issues">第 {{x.row}} 行 · {{x.reason}}</p></details>
  </section>
 </div>
 <div v-else-if="tab===3" class="card stack">
  <div class="row"><h3>Job Radar · 招聘数据</h3><button class="solid" :disabled="!!busy" @click="fetchRadar"><CloudDownload :size="16"/>获取最新快照</button></div>
  <p>只在点击获取后连接 GitHub。程序会校验文件并在本机建立索引，单期下载约 165 MB，索引约 700 MB。下载完成后需手动确认发布，独立薪资样本保持不变。</p>
  <p v-if="!meta.available.length">还没有下载其他快照。</p>
  <div v-for="name in meta.available" :key="name" class="release">
   <div class="row"><strong>{{name.slice(0,10)}} · Job Radar</strong>
    <span v-if="name===meta.feed" class="current">正在使用</span>
    <button v-else-if="name.slice(0,10)>=(meta.feed||'').slice(0,10)" class="outline" :disabled="!!busy" @click="compareRadar(name)">比较变化</button>
    <span v-else>历史快照</span>
   </div>
   <p>{{name}}</p>
   <template v-if="remote?.filename===name">
    <div class="summary-grid radar-counts"><div v-for="(label,k) in radarLabels"><p>{{label}}</p><b>{{num(remote.summary[k])}}</b></div></div>
    <p>按岗位编号比较 Job Radar 两期可检索集合。主要字段包括职位、企业、城市、学历、类别、招聘类型、发布日期和截止日期。移出检索可能为下架或到期。另有 {{remote.summary.expiring}} 条本机导入岗位到期。</p>
    <button class="solid" :disabled="!!busy" @click="publishRadar">发布此快照</button>
   </template>
  </div>
 </div>
 <div v-else class="card stack">
  <h3>本机收件箱</h3>
  <p>职镜运行时每分钟检查一次，每次最多处理 5 个写入完成至少 10 秒的文件。收件箱只放同一来源的标准表头文件，排序按文件修改时间。文件保留在原处。</p>
  <code>{{meta.inbox}}</code>
  <label>收件箱来源<input maxlength="60" v-model.trim="autoName" :disabled="!!meta.auto||!!busy" placeholder="例如 校园就业中心"/></label>
  <p>以当天为观测日。新增和更新会自动发布，超过截止日的岗位移出检索。含异常、下架操作或未识别必填列的文件会整批留待手动核对。相同内容不会反复处理。</p>
  <div class="row" v-if="meta.auto"><button class="outline" :disabled="!!busy" @click="configure(false)">暂停自动导入</button><button class="solid" :disabled="!!busy" @click="scan">立即检查</button></div>
  <button v-else class="solid" :disabled="!!busy||!autoName" @click="configure(true)">启用自动导入</button>
 </div>
 <section v-if="tab!==0" class="card stack">
  <h3>最近操作</h3>
  <p v-if="!meta.events.length">暂无操作记录</p>
  <div class="event" v-for="e in meta.events"><strong>{{e.action}}</strong><span>V{{e.release_id}} · {{e.message}}</span><p>{{date(e.at_time)}}</p></div>
 </section>
 </template>
</div>
</template>
<style scoped>
.version-bar h2{display:flex;gap:9px;align-items:center}.version-bar h2 svg{color:var(--primary)}
.current,.tip b{background:var(--tint);color:var(--primary);font-weight:600;padding:5px 10px;border-radius:8px}
.segments{width:fit-content;max-width:100%;flex-wrap:wrap}.segments button{display:flex;gap:7px}
.import-grid{display:grid;grid-template-columns:1.15fr 1fr;gap:16px;align-items:start}
.field-grid,.summary-grid{display:grid;gap:12px;grid-template-columns:repeat(2,minmax(0,1fr))}
.mapping{margin-top:14px}
.summary-grid{grid-template-columns:repeat(3,1fr)}
.radar-counts{grid-template-columns:repeat(auto-fit,minmax(150px,1fr))}
.summary-grid div,code{background:var(--soft);padding:10px 14px;border-radius:10px;overflow-wrap:anywhere}
.summary-grid b{font-size:21px}
.drop{border:1px dashed #60b6a9;display:flex;flex-direction:column;gap:6px;background:var(--tint);border-radius:12px;color:var(--primary);padding:26px 12px;font-size:15px}
.drop.drag,.drop:hover{border:1px solid var(--primary)}
.drop span{font-size:12px;color:var(--muted)}
.tip,.event{display:flex;align-items:flex-start;gap:12px}
.tip b{font-size:13px;line-height:1.2}
.event{flex-wrap:wrap;gap:10px}
.event p{margin-left:auto}
.example,.release,.event{border-top:1px solid var(--line);padding-top:12px}
.release{display:grid;gap:8px;min-width:0}
@media(max-width:820px){.import-grid{grid-template-columns:minmax(0,1fr)}.field-grid{grid-template-columns:minmax(0,1fr)}.segments button{font-size:12px;padding:6px 5px}.segments svg{display:none}.event p{margin:0}.summary-grid div{padding:8px}}
</style>
