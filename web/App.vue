<script setup lang="ts">
import {computed, ref, onMounted, defineAsyncComponent} from 'vue'
import {Compass,ChartNoAxesCombined,Bookmark,Search,MapPin,ChevronDown,ChevronLeft,ChevronRight,
  BriefcaseBusiness,GraduationCap,Database,
  ArrowUpDown,X,RefreshCw,Info} from 'lucide-vue-next'
import {setupTerms,request,num} from './tools'
import {me,sync,track,remove} from './member'
import {House,Sun,Moon} from 'lucide-vue-next'
import Home from './Home.vue'
import Clusters from './Clusters.vue'
import Compare from './Compare.vue'
import Overview from './Overview.vue'
import type {Criteria} from './insights'
import Workspace from './Workspace.vue'
import Brand from './Brand.vue'
import JobDetail from './JobDetail.vue'
const Market=defineAsyncComponent(()=>import('./Market.vue'))
interface Job {job_id:string;company:string;title:string;cities:string[]|null;recruit_type:string;education:string;role_category:string;published_on:string;seen:string;apply_end:string;grad_year:number}
interface Detail {source:string;version:string;skills:string[];description:string;requirements:string;job_url:string}
const types:Record<string,string>={intern:'实习',campus:'校招',social:'社招'}
const nav=['岗位探索','市场洞察','我的收藏','求职中心','首页']
const routes=['jobs','market','saved','desk','home']
const dark=ref(localStorage.getItem('cl-theme')==='dark')
function theme(){
 document.documentElement.dataset.theme=dark.value?'dark':'light'
}
function toggleTheme(){
 dark.value=!dark.value;localStorage.setItem('cl-theme',dark.value?'dark':'light');theme()
}
theme()
const marketView=ref(0),salary=computed(()=>marketView.value===2),workspace=ref<InstanceType<typeof Workspace>>()
const role=ref(''),skill=ref(''),alsoSkill=ref(''),alsoCity=ref('')
const chips=computed(()=>[role.value,skill.value,alsoCity.value,alsoSkill.value].filter(Boolean))
const icons=[Compass,ChartNoAxesCombined,Bookmark,BriefcaseBusiness,House]
const section=ref(4), keyword=ref(''),city=ref(''),kind=ref(''),degree=ref(''),recent=ref(false)
const includeBody=ref(false)
const page=ref(1),sort=ref('relevant'),items=ref<Job[]>([]),total=ref(0),job=ref<Job>(),detail=ref<Detail>()
const options=ref({skills:[] as string[],roles:[] as string[],stats:{batch:0,base_date:"",observed:"",revision:0,additions:0,raw:0,searchable:0,skill_records:0,skill_jobs:0,salary_samples:0,descriptions:0},aliases:{} as Record<string,string>,cities:[] as string[],regions:[] as string[],degrees:[] as string[],industries:[] as string[],local:'',models:[] as string[],cloud:''})
const pendingSave=ref('')
const saved=computed(()=>me.jobs.map(j=>j.job_id))
const tab=ref(0),showInfo=ref(false),mobile=ref(false),loading=ref(false),error=ref(''),detailError=ref(''),missingJob=ref(false)
const mode=ref(''),answers=ref<Record<string,string>>({}),pending=ref(''),modelError=ref('')
const resume=ref(''),compared=ref(false),panel=ref<InstanceType<typeof JobDetail>>(),list=ref<HTMLElement>()
const key=computed(()=>mode.value+'_'+job.value?.job_id)
const other=computed(()=>options.value.models.find(m=>m!==mode.value&&answers.value[m+'_'+job.value?.job_id])||'')
const previous=computed(()=>other.value?answers.value[other.value+'_'+job.value?.job_id]||'':'')
const report=ref(false),reportError=ref(''),working=ref(false)
const lastParams=ref(''),sample=ref({n:0,employers:0})
const groups=ref<{name:string,count:number,companies:number,hits:{job_id:string,title:string,company:string,evidence:string}[]}[]>([])
async function inspectSkills(){
  report.value=true;working.value=true;reportError.value=''
  try{
    const r=await request('/api/jobs?'+lastParams.value+'&analysis=true')
    sample.value=r;groups.value=r.groups
  }catch{reportError.value='读取失败，请关闭后重试。'}
  finally{working.value=false}
}
function openJob(id:string){
 report.value=false
 navigate(0,{},id)
}
function locations(j:Job) {return [...(j.cities||[])].sort((a,b)=>Number(b===city.value)-Number(a===city.value))}
async function save(id:string){
  if(!me.user){pendingSave.value=id;go(3);return}
  try{
    if(saved.value.includes(id))await remove(id)
    else await track(id)
    if(section.value===2)search()
  }catch(e){alert(String(e))}
}
let seq=0,selection=0
async function select(j:Job,click=false){
  const ticket=++selection
  job.value=j; detail.value=undefined;tab.value=0;compared.value=false;mobile.value=click;detailError.value='';modelError.value=''
  if(panel.value)panel.value.scrollTop()
  if(click && matchMedia('(max-width:850px)').matches)window.scrollTo(0,0)
  try{
    const d=await request('/api/detail?id='+encodeURIComponent(j.job_id))
    if(ticket===selection)detail.value=d
  }catch(e){if(ticket===selection)detailError.value=String(e)}
}
async function search(p=1,id?:string){
  const ticket=++seq
  page.value=p;loading.value=true;error.value='';missingJob.value=false;mobile.value=false
  const params=new URLSearchParams({alsoSkill:alsoSkill.value,alsoCity:alsoCity.value,role:role.value,skill:skill.value,q:keyword.value.trim(),city:city.value,kind:kind.value,degree:degree.value,
    sort:sort.value,recent:String(recent.value),body:String(includeBody.value),page:String(p)})
  if(section.value===0){
    const state=new URLSearchParams(params)
    if(id)state.set('id',id)
    history.replaceState(null,'','#jobs?'+state)
  }
  if(id)params.set('saved',id)
  if(section.value===2)params.set('saved',saved.value.join('|'))
  try{
    const r=await request('/api/jobs?'+params)
    if(ticket!==seq)return
    lastParams.value=params.toString();items.value=r.items;total.value=r.total
    missingJob.value=!r.items.length&&!!id
    if(list.value)list.value.scrollTop=0
    if(r.items.length)select(r.items[0],!!id)
    else job.value=undefined
  }catch(e){if(ticket===seq)error.value=String(e)}
  finally{if(ticket===seq)loading.value=false}
}
function apply(f:Criteria){
  keyword.value=f.q||'';city.value=f.city||'';kind.value=f.kind||'';degree.value=f.degree||''
  alsoCity.value=f.alsoCity||'';alsoSkill.value=f.alsoSkill||'';role.value=f.role||'';skill.value=f.skill||''
  includeBody.value=false;recent.value=false;sort.value='relevant'
}
function reset(){apply({});search()}
function renderRoute(){
  const [route,qs]=location.hash.slice(1).split('?')
  const params=new URLSearchParams(qs)
  let n=routes.indexOf(route)
  if(n<0)n=4
  if(n===2&&!me.user)n=3
  ++seq; ++selection;loading.value=false;error.value=''
  section.value=n;mobile.value=false;showInfo.value=false;report.value=false
  document.title='职镜 CareerLens · '+nav[n]
  if(n!==3)pendingSave.value=''
  items.value=[];job.value=undefined;total.value=0
  if(n===2)reset()
  if(n===0){
    apply({alsoSkill:params.get('alsoSkill')||'',alsoCity:params.get('alsoCity')||'',q:params.get('q')||'',city:params.get('city')||'',kind:params.get('kind')||'',degree:params.get('degree')||'',role:params.get('role')||'',skill:params.get('skill')||''})
    recent.value=params.get('recent')==='true'
    includeBody.value=params.get('body')==='true'
    sort.value=params.get('sort')==='new'?'new':'relevant'
    search(Number(params.get('page'))||1,params.get('id')||undefined)
  }
  window.scrollTo(0,0)
}
function navigate(n:number,f:Criteria={},id?:string){
  const params=new URLSearchParams({...f})
  if(id)params.set('id',id)
  const hash='#'+routes[n]+(params.size?'?'+params:'')
  if(location.hash!==hash)history.pushState(null,'',hash)
  renderRoute()
}
function go(n:number){
  if(n===1&&section.value!==1)marketView.value=0
  if(n===2&&!me.user)n=3
  navigate(n)
}
function explore(f:Criteria){navigate(0,f)}
function desk(i:number){
  go(3);workspace.value?.change(i)
}
async function read(review=false){
  const k=key.value
  pending.value=k;modelError.value=''
  try{
    const local=mode.value!=='cloud'
    const r=await request('/api/read',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({
      id:job.value?.job_id, mode:local?'local':'cloud', model:local?mode.value:undefined,
      previous:local&&review?previous.value.slice(0,800):''
    })})
    answers.value[k]=r.answer
  }catch(e){if(key.value===k)modelError.value=String(e)}
  finally{pending.value=''}
}
const stamp=computed(()=>options.value.stats.observed?
  '数据版本 V'+options.value.stats.batch+' · '+options.value.stats.observed.replaceAll('-','.'):'正在读取版本')
let optionSeq=0
async function reloadOptions(){
  const ticket=++optionSeq
  try{
    const r=await request('/api/options')
    if(ticket!==optionSeq)return
    const changed=options.value.stats.revision!==r.stats.revision
    options.value=r
    setupTerms(options.value.aliases)
    if(!mode.value)mode.value=options.value.local
    if(changed){
      answers.value={}
      if(section.value===0||section.value===2)renderRoute()
    }
  }catch(e){error.value=String(e)}
}
async function checkRevision(){
  if(document.hidden)return
  try{
    const r=await request('/api/revision')
    if(r.revision!==options.value.stats.revision)await reloadOptions()
  }catch{/* The local service can be manually stopped. */}
}
onMounted(async()=>{
  window.addEventListener('popstate',renderRoute)
  const initial=sync().catch(e=>error.value=String(e))
  if(location.hash.startsWith('#saved'))await initial
  renderRoute()
  await reloadOptions()
  window.addEventListener('focus',checkRevision)
  window.setInterval(checkRevision,15000)
})
</script>
<template>
<header>
 <div class="wrap top">
  <button class="logo" @click="go(4)" aria-label="职镜首页">
   <svg viewBox="0 0 40 40" width="38" height="38" fill="none" stroke-width="4.8"><circle cx="16.5" cy="16.5" r="12.2" stroke="#087b72"/><path d="M25 25L35 35" stroke="#087b72" stroke-linecap="round"/><path d="M7 24L16 15L21 20L30 10" stroke="#35c5ab" stroke-linejoin="round" stroke-linecap="round"/></svg>
   职镜 <b>CareerLens</b>
  </button>
  <nav><button v-for="i in [4,0,1,2,3]" :key="i" :aria-current="section===i?'page':undefined" :class="{active:section===i}" @click="go(i)"><component :is="icons[i]" :size="18"/>{{nav[i]}}<small v-if="i===2&&saved.length">{{saved.length}}</small></button></nav>
  <button class="state" @click="showInfo=true"><i/> 本地运行</button>
  <button class="theme" :aria-label="dark?'切换浅色':'切换深色'" @click="toggleTheme"><component :is="dark?Sun:Moon" :size="18"/></button>
  <button class="avatar" @click="go(3)" :title="me.user||'登录'">{{me.user?.slice(0,1)||'登录'}}</button>
 </div>
</header>
<main :class="{mobile,landing:section===4}">
 <div class="waves"><svg viewBox="0 0 950 200" preserveAspectRatio="none" aria-hidden="true">
 <path v-for="n in 32" :d="'M0 '+(140+n*2)+' C 185 '+(172-n*1.5)+' 265 '+(-42+n*5)+' 460 '+(63+n*2.3)+' S 755 '+(197-n*5)+' 965 '+(4+n*2)" fill="none" stroke="currentColor" stroke-width=".85"/>
 </svg></div>
 <div class="wrap">
  <Home v-if="section===4" :stamp="stamp" :key="options.stats.revision" :cities="options.cities" :saved="saved" @explore="explore" @open="openJob" @save="save" @market="go(1)" @desk="desk" @info="showInfo=true"/>
  <div class="hero" v-else>
   <div><h1>{{nav[section]}}</h1>
    <p v-if="section===0">从 <strong>{{options.stats.searchable?num(options.stats.searchable):'…'}}</strong> 条招聘记录中，找到适合你的机会</p>
    <p v-else-if="section===1">{{marketView===3?'从岗位描述中找出经常一起出现的技能组合':salary?'比较不同地区、行业和经验要求下的历史薪资':'按城市、学历、招聘类型和技能分析岗位分布'}}</p>
    <p v-else-if="section===2">当前账号已跟踪 {{saved.length}} 个岗位</p>
    <p v-else>管理个人简历、查看匹配依据，记录每一次求职进展</p></div>
   <button class="snapshot" @click="showInfo=true"><Database :size="15"/>{{section===1&&salary?'BOSS 历史样本':stamp}} <Info :size="14"/></button>
  </div>
  <div v-if="section===3&&pendingSave" class="card save-prompt">
   <span>{{me.user?'确认将刚才的岗位加入当前账号？':'请先登录，再将刚才的岗位保存到本机账号。'}}</span>
   <button v-if="me.user" class="solid" @click="save(pendingSave);pendingSave=''" :disabled="saved.includes(pendingSave)">{{saved.includes(pendingSave)?'已收藏':'确认收藏'}}</button>
   <button @click="pendingSave=''">关闭</button>
  </div>
  <Workspace ref="workspace" :revision="options.stats.revision" @updated="reloadOptions" v-show="section===3" :key="me.user||''" :cities="options.cities" :model="options.local" @open="openJob" @browse="go(0)" @logout="resume='';compared=false;answers={}"/>
  <div v-if="section===1" class="market-tabs segments">
   <button v-for="(v,i) in ['岗位分布','城市对比','薪资分析','技能聚类']" :aria-pressed="marketView===i" @click="marketView=i">{{v}}</button>
  </div>
  <KeepAlive :key="options.stats.revision+'compare'"><Compare v-if="section===1&&marketView===1" :options="options" @explore="explore"/></KeepAlive>
  <KeepAlive :key="options.stats.revision+'overview'"><Overview v-if="section===1&&marketView===0" :options="options" @explore="explore"/></KeepAlive>
  <KeepAlive :key="options.stats.revision+'clusters'"><Clusters v-if="section===1&&marketView===3" @open="openJob"/></KeepAlive>
  <Market v-if="section===1&&salary" :options="options" :key="String(dark)"/>
  <template v-if="section===0||section===2">
   <div class="extra" v-if="chips.length">
    <button v-if="alsoCity" @click="alsoCity='';search()">同时覆盖 · {{alsoCity}} <X :size="14"/></button>
    <button v-if="alsoSkill" @click="alsoSkill='';search()">同时提及 · {{alsoSkill}} <X :size="14"/></button>
    <button v-if="role"  @click="role='';search()">类别 · {{role}} <X :size="14"/></button>
    <button v-if="skill" @click="skill='';search()">技能 · {{skill}} <X :size="14"/></button>
   </div>
   <form class="filters" @submit.prevent="search()">
    <div class="query"><Search :size="20"/><input aria-label="关键词" placeholder="搜索职位或公司" v-model="keyword"/><button type="button" aria-label="清空关键词" v-if="keyword" @click="keyword='';search()"><X :size="15"/></button></div>
    <label><MapPin/><select v-model="city" aria-label="工作城市" @change="search()"><option value="">全部城市</option><option v-for="c in options.cities">{{c}}</option></select><ChevronDown/></label>
    <label><BriefcaseBusiness/><select v-model="kind" aria-label="招聘类型" @change="search()"><option value="">招聘类型</option><option v-for="(t,k) in types" :value="k">{{t}}</option></select><ChevronDown/></label>
    <label><GraduationCap/><select v-model="degree" aria-label="学历要求" @change="search()"><option value="">学历要求</option><option v-for="t in ['大专','本科','硕士','博士','其他']">{{t}}</option></select><ChevronDown/></label>
    <button class="solid"><Search :size="17"/>搜索岗位</button>
   </form>
   <div class="tools">
    <div>共 <strong>{{num(total)}}</strong> 个岗位</div>
    <label class="toggle"><input type="checkbox" v-model="includeBody" @change="search()"/>含岗位正文</label>
    <label class="toggle"><input type="checkbox" v-model="recent" @change="search()"/>近 7 天观测到</label>
    <button class="reset" @click="reset"><RefreshCw :size="14"/>重置</button>
    <button class="inspect" :disabled="!items.length||working||loading" @click="inspectSkills"><ChartNoAxesCombined :size="16"/>技能分析</button>
    <label class="sort"><ArrowUpDown :size="15"/><select v-model="sort" aria-label="排序" @change="search()"><option value="relevant">相关度优先</option><option value="new">最新发布</option></select><ChevronDown :size="14"/></label>
   </div>
   <div v-if="loading&&!items.length" class="skeleton"><i class="placeholder" v-for="i in 3"/></div>
   <div v-else-if="error||(!items.length&&!loading)" class="empty card"><Compass :size="36"/><h3>{{error|| (missingJob?'该岗位已移出当前数据版本，投递记录仍保留':(section===2&&!saved.length?'还没有收藏岗位':'没有找到符合条件的岗位'))}}</h3><button class="solid" @click="section===2&&!saved.length?go(0):reset()">{{section===2&&!saved.length?'去探索岗位':(missingJob?'浏览全部岗位':'清空筛选')}}</button></div>
   <div v-else class="split" :class="{loading}">
    <aside ref="list">
     <article class="card result" v-for="j in items" :key="j.job_id" :class="{chosen:job?.job_id===j.job_id}" @click="select(j,true)" tabindex="0" @keydown.enter.self="select(j,true)">
      <div class="line"><Brand :name="j.company"/><div class="flex"><h3 :title="j.title">{{j.title}}</h3><div class="muted">{{j.company}}</div></div>
       <button class="save" :class="{marked:saved.includes(j.job_id)}" :aria-label="saved.includes(j.job_id)?'取消收藏':'收藏岗位'" @click.stop="save(j.job_id)"><Bookmark :size="19"/></button>
      </div>
      <div class="chips"><span><MapPin :size="13"/>{{locations(j)[0]||'地点待确认'}}{{(j.cities?.length||0)>1?'等':''}}</span><span>{{types[j.recruit_type]}}</span><span v-if="j.education">{{j.education}}</span><span v-if="j.role_category">{{j.role_category}}</span></div>
     </article>
     <div class="pager"><button :disabled="page<=1" @click="search(page-1)"><ChevronLeft/></button>{{page}} / {{Math.ceil(total/12)}}<button :disabled="page*12>=total" @click="search(page+1)"><ChevronRight/></button></div>
    </aside>
    <JobDetail v-if="job" ref="panel" :key="job.job_id"
      :job="job" :detail="detail" :detail-error="detailError" :saved="saved" :city="city"
      :options="options" :answers="answers" :pending="pending" :answer-key="key"
      :previous="previous" :other="other"
      v-model:tab="tab" v-model:mode="mode" v-model:resume="resume" v-model:compared="compared" v-model:model-error="modelError"
      @save="save" @read="read" @toggle-mobile="mobile=false"/>
   </div>
  </template>
 </div>
</main>
<div class="overlay" v-if="report" @click.self="report=false"><section class="card copy report" role="dialog">
 <button style="float:right" aria-label="关闭技能分析" @click="report=false"><X/></button><h3>筛选结果中的高频技能</h3>
 <p v-if="working||reportError">{{reportError||'正在核对岗位正文…'}}</p>
 <template v-else>
  <p>共 {{num(total)}} 条结果，其中 {{num(sample.n)}} 条有正文，涉及 {{num(sample.employers)}} 家企业。按有正文的岗位计算提及率，展示前 20 项及原文示例。提及不等于必备。</p>
  <p v-if="!groups.length">当前样本未发现词典中的技能。</p>
  <details v-for="g in groups" :key="g.name">
   <summary>{{g.name}} <span>{{g.count}} 个岗位 · {{g.companies}} 家企业 · {{Math.round(100*g.count/sample.n)}}%</span>
    <div :style="{width:100*g.count/sample.n+'%'}"></div></summary>
   <button class="evidence" v-for="hit in g.hits" @click="openJob(hit.job_id)">
    <strong>{{hit.company}} · {{hit.title}}</strong>
    <p>{{hit.evidence}}</p>
   </button>
  </details>
 </template>
</section></div>
<div class="overlay" v-if="showInfo" @click.self="showInfo=false"><section role="dialog" class="card copy"><button style="float:right" @click="showInfo=false"><X/></button><h3>数据与隐私</h3>
<div v-if="options.stats.raw" class="dbstats">
<strong>DuckDB · 招聘分析库</strong>
<p>{{num(options.stats.raw)}} 条原始记录，含 {{num(options.stats.salary_samples)}} 条独立薪资样本。{{num(options.stats.searchable)}} 个可搜索岗位中，{{num(options.stats.descriptions)}} 个有正文，{{num(options.stats.skill_jobs)}} 个命中技能词典，共 {{num(options.stats.skill_records)}} 条技能记录。</p>
<strong>SQLite · 个人业务库</strong>
<p>仅本机使用。密码采用 Argon2 哈希保存，简历和备注为明文，请使用脱敏内容。</p>
</div>
<p>当前版本 V{{options.stats.batch}}，观测日 {{options.stats.observed}}。基础数据来自 Job Radar {{options.stats.base_date}} 快照，另有 {{num(options.stats.additions)}} 条可搜索的本机导入岗位。近 7 天从当前观测日向前计算，观测日期不等同于发布日期。</p>
<button v-if="me.owner" class="outline" @click="desk(3)">管理岗位数据</button>
<p>薪资分析使用独立的 BOSS 直聘历史样本，不推算单个岗位薪资。</p>
<p>收藏、投递记录、主动保存的简历、生成的报告和追问保存在本机业务数据库。单岗简历对照在浏览器内完成。AI 解读默认使用本机 Ollama，仅在手动选择已配置的云端并点击生成时才外发岗位文本。</p></section></div>
</template>
