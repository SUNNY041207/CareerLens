<script setup lang="ts">
import {computed,ref} from 'vue'
import {ArrowLeft,Bookmark,MapPin,BriefcaseBusiness,GraduationCap,CalendarDays,ExternalLink,FileCheck2,Clock3,Sparkles,ShieldCheck} from 'lucide-vue-next'
import Brand from './Brand.vue'
import {has} from './tools'

interface Job {job_id:string;company:string;title:string;cities:string[]|null;recruit_type:string;education:string;role_category:string;published_on:string;seen:string;apply_end:string;grad_year:number}
interface Detail {source:string;version:string;skills:string[];description:string;requirements:string;job_url:string}
const props=defineProps<{
  job:Job;detail?:Detail;detailError:string;saved:string[];city:string
  options:{models:string[],cloud:string};answers:Record<string,string>;pending:string
  answerKey:string;previous:string;other:string
}>()
const emit=defineEmits<{save:[string],read:[boolean],'toggle-mobile':[]}>()
const tab=defineModel<number>('tab',{required:true})
const mode=defineModel<string>('mode',{required:true})
const resume=defineModel<string>('resume',{required:true})
const compared=defineModel<boolean>('compared',{required:true})
const modelError=defineModel<string>('modelError',{required:true})
const types:Record<string,string>={intern:'实习',campus:'校招',social:'社招'}
const panel=ref<HTMLElement>()
const label=(name:string)=>name.replace('qwen3.5:','Qwen3.5 · ').replace('b-q4_K_M','B')
const terms=computed(()=>props.detail?.skills||[])
const matches=computed(()=>terms.value.filter(t=>has(resume.value,t)))
const missing=computed(()=>terms.value.filter(t=>!has(resume.value,t)))
const answer=computed(()=>props.answers[props.answerKey])
function locations(j:Job){return [...(j.cities||[])].sort((a,b)=>Number(b===props.city)-Number(a===props.city))}
function parts(s:string){return (s||'').split(/\n+/).map(v=>v.trim()).filter(Boolean)}
function scrollTop(){if(panel.value)panel.value.scrollTop=0}
defineExpose({scrollTop})
</script>
<template>
<section class="card detail" ref="panel">
 <button class="back" @click="$emit('toggle-mobile')"><ArrowLeft/>返回列表</button>
 <div class="line big"><Brand :name="job.company"/><div class="flex"><h2>{{job.title}}</h2><div class="company">{{job.company}} <span v-if="job.role_category">· &nbsp;{{job.role_category}}</span></div></div>
   <button class="save outline" :class="{marked:saved.includes(job.job_id)}" @click="emit('save',job.job_id)"><Bookmark :size="17"/>{{saved.includes(job.job_id)?'已收藏':'收藏'}}</button>
 </div>
 <div class="meta"><span><MapPin/>{{locations(job).join(' / ')||'城市待确认'}}</span><span><BriefcaseBusiness/>{{types[job.recruit_type]}}</span><span><GraduationCap/>{{job.education||'学历待确认'}}</span><span v-if="job.published_on"><CalendarDays/>{{job.published_on}} 发布</span></div>
 <div class="actions">
   <a v-if="detail?.job_url" class="solid" :href="detail.job_url" target="_blank" rel="noopener noreferrer">查看原岗位 <ExternalLink :size="16"/></a>
   <button class="outline" @click="tab=1"><FileCheck2 :size="17"/>简历对照</button>
   <div class="seen"><span v-if="detail">{{detail.source==='radar'?'Job Radar · '+detail.version:detail.source+' · V'+detail.version}}</span><Clock3 :size="14"/>{{job.seen}} 观测</div>
 </div>
 <div class="tabs"><button v-for="(t,i) in ['岗位详情','简历对照','AI 解读']" :class="{active:tab===i}" @click="tab=i"><Sparkles v-if="i===2" :size="16"/>{{t}}</button></div>
 <div v-if="!detail" class="notice">{{detailError||'正在读取岗位…'}}</div>
 <template v-else-if="tab===0">
  <div v-if="terms.length" class="skillset"><strong>技能关键词</strong><div class="chips"><span v-for="t in terms.slice(0,10)">{{t}}</span></div></div>
  <div class="copy" v-for="(s,i) in [detail.description,detail.requirements]"><template v-if="s"><h3>{{i?'任职要求':'岗位职责'}}</h3><p v-for="p in parts(s)">{{p}}</p></template></div>
  <div class="notice">截止日期{{job.apply_end||'未注明'}} · 毕业届次{{job.grad_year||'待确认'}}。投递前请核对招聘原页。</div>
 </template>
 <div v-else-if="tab===1" class="copy compare">
   <h3>对照你的项目经历</h3><p><ShieldCheck :size="16"/> 在浏览器内比对，输入内容不会保存或发送给模型。</p>
   <textarea v-model="resume" @input="compared=false" placeholder="粘贴脱敏简历或一段项目经历，例如「用 Python 和 LangChain 搭建 RAG 问答服务」"></textarea>
   <div class="actions"><button class="solid" :disabled="!resume.trim()" @click="compared=true">开始对照</button><button @click="resume='';compared=false">清空</button></div>
   <template v-if="compared">
    <div v-if="!terms.length" class="notice">没有提取到词典内的技能，请对照招聘原文。</div>
    <template v-else><h3>经历中提及 {{matches.length}} / {{terms.length}} 个技能词</h3>
     <p>仅比较关键词。未提及的技能不代表不会，提及也不代表满足要求。</p>
     <div v-for="t in [...matches,...missing]" class="evidence">
      <strong>{{t}}</strong><span>{{matches.includes(t)?'双方提及':'经历未提及'}}</span>
      <p>岗位 · {{parts([detail.requirements,detail.description].filter(Boolean).join('\n')).find(p=>has(p,t))}}</p>
      <p v-if="matches.includes(t)">经历 · {{parts(resume).find(p=>has(p,t))}}</p>
     </div>
    </template>
   </template>
 </div>
 <div v-else class="copy">
   <h3>AI 岗位解读</h3>
   <p>依据岗位原文整理工作重点、应聘要求和面试准备建议。</p>
   <div class="actions">
    <select v-model="mode" @change="modelError=''" aria-label="推理服务">
      <option v-if="!options.models.length" value="" disabled>未检测到本地模型</option>
      <option v-for="m in options.models" :key="m" :value="m">本地 · {{label(m)}}</option>
      <option value="cloud" :disabled="!options.cloud">云端 · {{options.cloud||'未配置'}}</option>
    </select>
    <button class="solid" :disabled="!mode||!!pending||(!detail.description&&!detail.requirements)" @click="emit('read',false)"><Sparkles :size="17"/>{{pending?'解读中…':answer?'重新解读':'生成解读'}}</button>
    <button class="outline" v-if="previous&&mode!=='cloud'" :disabled="!!pending" @click="emit('read',true)">接续复核</button>
   </div>
   <p v-if="mode==='cloud'">点击后会把岗位标题和正文发送给已配置的云端模型，可能产生费用。</p>
   <div v-if="pending" class="notice">正在等待模型返回，切换岗位后可回来查看。</div>
   <div v-if="answer" class="answer">{{answer}}</div>
   <details v-if="other&&mode!=='cloud'" class="notice">
     <summary>查看 {{label(other)}} 的解读 · 点击「接续复核」可交给当前模型核对</summary>
     <div style="white-space:pre-wrap">{{previous}}</div>
   </details>
   <p v-if="!mode">请检查 Ollama 是否运行、模型是否已安装，再刷新页面。</p>
   <p v-if="modelError">{{modelError}}</p>
   <p class="notice">AI 输出仅供准备参考，请与原文交叉核对。</p>
 </div>
</section>
</template>
