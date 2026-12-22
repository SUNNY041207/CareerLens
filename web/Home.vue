<script setup lang="ts">
import {computed,onMounted,ref,watch} from 'vue'
import {Search,MapPin,BriefcaseBusiness,Building2,GraduationCap,ArrowUpRight,ChevronDown,ChevronRight,Bookmark,ChartNoAxesColumn,Database,FileCheck2,ClipboardList,BookOpenCheck} from 'lucide-vue-next'
import {request,num} from './tools'
import {me} from './member'
import {kinds,type Overview,type Criteria} from './insights'
import Brand from './Brand.vue'
import Ranking from './Ranking.vue'
import Skyline from './Skyline.vue'
defineProps<{stamp:string;cities:string[],saved:string[]}>()
const emit=defineEmits<{explore:[Criteria],open:[string],save:[string],market:[],info:[],desk:[number]}>()
interface Pick {job_id:string;title:string;company:string;skills:string[];education:string;role_category:string;city:string;published_on:string}
const data=ref<Overview>(),jobs=ref<Pick[]>([]),focus=ref('intern'),city=ref(''),q=ref('')
const issue=ref(''),jobsError=ref(''),busy=ref(false)
const metrics=computed(()=>[
 {label:'可搜索岗位',value:data.value?.total,icon:BriefcaseBusiness,filter:{}},
 {label:'招聘企业',value:data.value?.employers,icon:Building2,filter:null},
 {label:'实习岗位',value:data.value?.kinds.find(r=>r.label==='intern')?.n,icon:BookOpenCheck,filter:{kind:'intern'}},
 {label:'校园招聘',value:data.value?.kinds.find(r=>r.label==='campus')?.n,icon:GraduationCap,filter:{kind:'campus'}}
])
async function overview(){
 issue.value=''
 try{data.value=await request('/api/overview')}catch{issue.value='暂时无法读取岗位统计'}
}
let seq=0
async function featured(){
 const ticket=++seq
 busy.value=true;jobsError.value=''
 try{
  const result=await request('/api/featured?kind='+focus.value)
  if(ticket===seq)jobs.value=result
 }catch{if(ticket===seq)jobsError.value='暂时无法读取精选岗位'}
 finally{if(ticket===seq)busy.value=false}
}
watch(focus,featured)
onMounted(()=>{overview();featured()})
</script>
<template>
<div class="home">
 <section class="cover">
  <Skyline/>
  <div class="intro">
   <button class="stamp" @click="emit('info')"><Database :size="14"/>{{stamp}}</button>
   <h1>下一份工作，<span>去哪里？</span></h1>
   <form class="finder" @submit.prevent="emit('explore',{q,city})">
    <label><MapPin :size="18"/><select v-model="city" aria-label="首页工作城市"><option value="">全部城市</option><option v-for="c in cities">{{c}}</option></select><ChevronDown :size="14"/></label>
    <input v-model.trim="q" aria-label="搜索岗位或公司" placeholder="输入岗位名称或公司" maxlength="100"/>
    <button class="solid"><Search :size="18"/>搜索岗位</button>
   </form>
   <div class="suggest">试试搜索<button v-for="term in ['数据分析','Agent','Java','产品经理','新媒体运营']" @click="emit('explore',{q:term,city})">{{term}}</button></div>
  </div>
 </section>
 <div v-if="issue" class="notice">{{issue}}<button @click="overview">重试</button></div>
 <section v-else class="strip card">
  <button v-for="m in metrics" :key="m.label" @click="m.filter?emit('explore',m.filter):emit('market')">
   <i><component :is="m.icon" :size="23"/></i><span>{{m.label}}<b v-if="m.value!==undefined">{{num(m.value)}}</b><b v-else class="placeholder"/></span>
  </button>
 </section>
 <div class="member-line card" v-if="me.user">
  <strong>{{me.user}} 的求职进度</strong>
  <button @click="emit('desk',0)"><FileCheck2 :size="17"/>{{me.profile?'更新简历':'完善简历'}}</button>
  <button @click="emit('desk',1)">推荐报告 {{me.reports.length}} <ChevronRight :size="15"/></button>
  <button @click="emit('desk',2)"><ClipboardList :size="17"/>跟踪 {{me.jobs.length}} · 面试 {{me.jobs.filter(j=>j.stage==='面试').length}} <ChevronRight :size="15"/></button>
 </div>
 <div class="home-grid">
  <section class="card picks">
   <div class="panel-title"><h2><BriefcaseBusiness/>岗位精选</h2>
    <div class="segments"><button v-for="(v,k) in kinds" :aria-pressed="focus===k" @click="focus=k">{{v}}</button></div>
    <button class="more" @click="emit('explore',{kind:focus})">查看全部 <ChevronRight :size="15"/></button>
   </div>
   <div v-if="busy" class="skeleton"><i v-for="i in 5" class="placeholder"/></div>
   <button v-else-if="jobsError" class="notice" @click="featured">{{jobsError}}，点击重试</button>
   <div v-else v-for="j in jobs" :key="j.job_id" class="pick">
    <button class="pick-main" @click="emit('open',j.job_id)">
     <Brand :name="j.company"/>
     <span class="pick-copy"><b>{{j.title}}</b><span>{{j.company}}　·　{{j.city}} {{j.education?'　·　'+j.education:''}}</span></span>
     <span class="labels"><span v-for="s in j.skills.slice(0,2)">{{s}}</span></span>
    </button>
    <button class="save" :class="{marked:saved.includes(j.job_id)}" :aria-label="saved.includes(j.job_id)?'取消收藏':'收藏岗位'" @click="emit('save',j.job_id)"><Bookmark :size="19"/></button>
   </div>
   <p class="legend">选自标明单一地点且含至少两个技能词的岗位，按发布时间排序，每家企业展示一条。</p>
  </section>
  <div class="rail">
   <section class="card">
    <div class="panel-title"><h2><ChartNoAxesColumn/>热门城市</h2><button class="more" @click="emit('market')">市场洞察 <ArrowUpRight :size="16"/></button></div>
    <Ranking v-if="data" :rows="data.cities.slice(0,6)" numbered @pick="city=>emit('explore',{city})"/>
    <div v-else class="skeleton"><i class="placeholder"/></div>
    <p class="legend">按岗位数排序，多地岗位计入各对应城市。</p>
   </section>
   <section class="card">
    <div class="panel-title"><h2>高频技能</h2><span class="muted">按提及岗位数</span></div>
    <div class="skill-links"><button v-for="r in data?.skills" @click="emit('explore',{skill:r.label})">{{r.label}}<span>{{num(r.n)}}</span></button></div>
   </section>
  </div>
 </div>
</div>
</template>
