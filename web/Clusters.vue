<script setup lang="ts">
import {computed,ref} from 'vue'
import {ArrowUpRight,Download,Layers3} from 'lucide-vue-next'
import {request,num} from './tools'
import {exportTable} from './insights'

type Job={job_id:string;title:string;company:string;skills:string[]}
type Group={n:number;pair:number|null;terms:{name:string;rate:number;base:number;count:number}[];examples:Job[];audit:Job[]}
type Run={k:number;score:number;sse:number;groups:Group[]}
type Report={stats:{searchable:number;batch:number;observed:string};best:number|null;dimensions:number;n:number;distinct:number;sample:number;runs:Run[];skipped:{k:number;reason:string}[]}
const emit=defineEmits<{open:[string]}>()
const data=ref<Report>(),k=ref(0),index=ref(0),audit=ref(false),error=ref('')
const run=computed(()=>data.value?.runs.find(r=>r.k===k.value))
const group=computed(()=>run.value?.groups[index.value])
const skipped=computed(()=>(data.value?.skipped||[]).map(s=>'K='+s.k+'（'+s.reason+'）').join('、'))
const pct=(v:number)=>(100*v).toFixed(1)+'%'
const label=(g:Group)=>g.terms.slice(0,2).map(t=>t.name).join(' · ')||'混合技能'
async function load(){
 error.value=''
 try{
  const result:Report=await request('/api/clusters')
  data.value=result
  k.value=result.best??0
 }catch(e){
  error.value=e instanceof Error&&e.message.includes('数据版本')?e.message:'聚类分析加载失败，请确认服务和数据版本。'
 }
}
function download(review:boolean){
 const d=data.value,r=run.value
 if(!d||!r)return
 const version='V'+d.stats.batch
 const table:(string|number)[][]=review?
  [['版本','日期','K','组号','特征技能','岗位编号','岗位','企业','命中技能','与原文相符/部分相符/不符/无法判断','证据与备注']]:
  [['版本','日期','样本量','K','轮廓系数','SSE','组号','特征技能','组内岗位数','前两项同时提及岗位数','技能','提及岗位数','组内提及率','全样本提及率']]
 if(review){
  r.groups.forEach((g,i)=>g.audit.forEach(j=>table.push([version,d.stats.observed,r.k,i+1,label(g),j.job_id,j.title,j.company,j.skills.join(' / '),'',''])))
 }else{
  d.runs.forEach(v=>v.groups.forEach((g,i)=>g.terms.forEach(t=>table.push([version,d.stats.observed,d.n,v.k,v.score,v.sse,i+1,label(g),g.n,g.pair??'',t.name,t.count,pct(t.rate),pct(t.base)]))))
 }
 exportTable((review?'岗位核对-K'+r.k:'技能聚类实验')+'-'+version,table)
}
load()
</script>

<template>
<div class="clusters">
 <div v-if="error" class="card">{{error}} <button class="outline" @click="load">重新加载</button></div>
 <div v-else-if="!data" role="status" class="card">正在本机计算技能组合并比较不同分组，首次分析需要几秒钟…</div>
 <div v-else-if="!run||!group" class="card">当前版本的技能组合不足，暂时无法比较分组。</div>
 <template v-else>
  <section class="card">
   <div class="head">
    <h2><Layers3 :size="20"/>岗位技能组合</h2>
    <div class="buttons"><button class="outline" @click="download(false)"><Download :size="15"/>实验数据</button>
     <button class="outline" @click="download(true)"><Download :size="15"/>核对表 · K={{k}}</button></div>
   </div>
   <p>在 {{num(data.stats.searchable)}} 个岗位中，{{num(data.n)}} 个至少提及 3 项词典技能，占 {{pct(data.n/data.stats.searchable)}}。共识别 {{data.dimensions}} 项技能、{{num(data.distinct)}} 种组合。</p>
   <div class="scores" :style="{'--runs':Math.max(1,data.runs.length)}">
    <div class="axis"><b>分组数</b><span>轮廓系数</span><span>组内平方和</span></div>
    <button v-for="v in data.runs" :key="v.k" :aria-pressed="k===v.k" @click="k=v.k;index=0">
     <b>K = {{v.k}} <small v-if="v.k===data.best">最高</small></b><strong>{{v.score.toFixed(4)}}</strong><span>{{num(Math.round(v.sse))}}</span>
    </button>
   </div>
   <p v-if="skipped">以下分组数未纳入比较：{{skipped}}。</p>
   <p>点击切换分组数。K-Means 使用归一化的技能向量，在同一批 {{num(data.sample)}} 个抽样岗位上比较轮廓系数，越高表示组间越容易区分。<b>各组技能有重叠，分组仅用于探索。</b></p>
  </section>
  <div class="split">
   <section class="card">
    <div class="head"><h2>技能分组</h2><span>岗位数 / 入样占比</span></div>
    <button v-for="(g,i) in run.groups" :key="i" class="bucket" :aria-pressed="index===i" @click="index=i">
     <div class="head"><b>{{i+1}}　{{label(g)}}</b><span>{{num(g.n)}}　{{pct(g.n/data.n)}}</span></div>
     <div class="track"><i :style="{width:pct(g.n/data.n)}"/></div>
    </button>
   </section>
   <section class="card">
    <div class="head"><h2>{{label(group)}}</h2><span>{{num(group.n)}} 个岗位</span></div>
    <p><b v-if="group.pair!==null">同时提及两项的有 {{num(group.pair)}} 个（{{pct(group.pair/group.n)}}）。</b>技能按提及率差值排序，竖线表示全样本提及率。</p>
    <div v-for="t in group.terms" :key="t.name" class="term">
     <b>{{t.name}}</b><div class="track"><i :style="{width:pct(t.rate)}"/><em :style="{left:pct(t.base)}"/></div>
     <span>{{pct(t.rate)}} <small> / {{pct(t.base)}}</small></span>
    </div>
    <div class="segments">
     <button :aria-pressed="!audit" @click="audit=false">代表岗位</button>
     <button :aria-pressed="audit" @click="audit=true">随机核对</button>
    </div>
    <p>{{audit?'每组随机抽取至多 5 个岗位，与核对表一致。点击查阅原文。':'按距离组中心从近到远选取，同一企业只展示一次。'}}</p>
    <button class="example" v-for="j in (audit?group.audit:group.examples)" :key="j.job_id" @click="emit('open',j.job_id)">
     <b>{{j.title}}</b><span>{{j.company}}</span><ArrowUpRight :size="15"/>
    </button>
   </section>
  </div>
 </template>
</div>
</template>

<style scoped>
.clusters{padding-bottom:32px;font-size:14px;font-variant-numeric:tabular-nums}
.card{padding:21px 24px;min-width:0}
.head,.buttons,h2,.outline,.example{display:flex;align-items:center;gap:9px}
.head{justify-content:space-between;flex-wrap:wrap}
h2{font-size:17px;margin:0}
.outline{font-size:13px;gap:6px}
p,.head>span,.example span,.term small,.axis,.scores button span{color:var(--muted);font-size:13px}
p{line-height:1.7;margin:10px 0}
p:last-child{margin-bottom:0}
.scores{display:grid;grid-template-columns:90px repeat(var(--runs,7),minmax(0,1fr));gap:8px;margin-top:15px}
.scores>*{display:grid;align-content:center;gap:5px;border-radius:10px;padding:10px 0}
.scores button{background:var(--soft);text-align:center;justify-items:center;border:1px solid transparent}
.scores small,.scores strong,.example:hover,.bucket[aria-pressed=true] b{color:var(--primary)}
.scores strong{font-size:18px}
.scores button[aria-pressed=true],.bucket[aria-pressed=true]{border-color:var(--primary);background:var(--tint)}
.split{display:grid;grid-template-columns:2fr 3fr;gap:16px;margin-top:16px;align-items:start}
.bucket{display:block;width:100%;padding:12px;margin-top:10px;border-radius:10px;border:1px solid transparent}
.bucket:hover,.scores button:hover{background:var(--tint)}
.track{height:8px;position:relative;background:var(--bar);border-radius:9px}
.bucket .track{margin-top:10px}
.track i{display:block;height:100%;border-radius:9px;background:var(--primary)}
.track em{position:absolute;top:-3px;width:2px;height:14px;background:var(--ink);box-shadow:0 0 0 1px var(--surface)}
.term{display:grid;align-items:center;grid-template-columns:100px 1fr 118px;gap:10px;line-height:2.2;overflow-wrap:anywhere}
.term span{text-align:right}
.segments{margin-top:18px;width:fit-content}
.example{width:100%;border-top:1px solid var(--line);padding:11px 0;text-align:left}
.example span{flex:0 1 36%;text-align:right;margin-left:auto}
.example b,.example span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.example svg{flex:none}
@media(max-width:930px){
 .split{grid-template-columns:1fr}
 .scores{grid-template-columns:repeat(auto-fit,minmax(72px,1fr))}
}
@media(max-width:560px){
 .card{padding:14px}
 .scores{gap:4px;font-size:12px;grid-template-columns:repeat(auto-fit,minmax(54px,1fr))}
 .scores small{display:block;font-size:10px}
 .scores strong{font-size:14px}
 .axis,.scores button span{font-size:11px}
 .term{grid-template-columns:76px 1fr 96px;gap:6px;font-size:12px}
 .term small{font-size:11px}
 .bucket{padding:9px}
}
</style>
