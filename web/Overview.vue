<script setup lang="ts">
import {computed,ref,watch} from 'vue'
import {Download,ArrowRight,RotateCcw} from 'lucide-vue-next'
import {request,num} from './tools'
import {kinds,exportTable,fieldLabel,type Overview,type Criteria} from './insights'
import Ranking from './Ranking.vue'
const props=defineProps<{options:{stats:{observed:string;batch:number};cities:string[],roles:string[],skills:string[]}}>()
const emit=defineEmits<{explore:[Criteria]}>()
const empty=()=>({city:'',kind:'',degree:'',role:'',skill:''})
const query=ref(empty()),data=ref<Overview>(),error=ref(''),loading=ref(false)
let ticket=0
async function load(){
 const current=++ticket
 loading.value=true;error.value=''
 try{
  const result=await request('/api/overview?'+new URLSearchParams(query.value))
  if(ticket===current)data.value=result
 }catch{if(ticket===current)error.value='读取分析数据失败，请重试'}
 finally{if(ticket===current)loading.value=false}
}
watch(query,load,{deep:true,immediate:true})
const groups=computed(()=>{
 const d=data.value
 if(!d)return []
 return [
  {field:'city',name:query.value.city?'同一岗位覆盖的地点':'工作地点',rows:d.cities,base:d.total,note:'前 10 个地点，多地岗位分别计入，排除全国、不限和海外标签'},
  {field:'skill',name:query.value.skill?'共同提及的技能':'高频技能',rows:d.skills,base:d.descriptions,note:'前 10 项，同一岗位每个技能只计一次，提及不代表必备'},
  {field:'role',name:'岗位类别',rows:d.roles,base:d.classified,note:'前 8 类，排除未填写类别的岗位'},
  {field:'degree',name:'学历要求',rows:d.degrees,base:d.educated,note:'按学历归类，排除未填写的岗位；“其他”为未识别的学历写法'},
  {field:'kind',name:'招聘类型',rows:d.kinds,base:d.total,note:'按实习、校招和社招统计'}
 ]
})
function drill(key:string,v:string){
 const filters:Criteria={...query.value}
 if(key==='city'&&filters.city&&filters.city!==v)filters.alsoCity=v
 else if(key==='skill'&&filters.skill&&filters.skill!==v)filters.alsoSkill=v
 else Object.assign(filters,{[key]:v})
 emit('explore',filters)
}
function download(){
 const f=query.value
 exportTable('岗位分布',[
  ['观测日','数据版本','工作地点','招聘类型','学历','类别','技能','维度','分组','岗位数','分母','占比','统计说明'],
  ...groups.value.flatMap(g=>g.rows.map(r=>[props.options.stats.observed,'V'+props.options.stats.batch,f.city,fieldLabel(f.kind),f.degree,f.role,f.skill,g.name,fieldLabel(r.label),r.n,g.base,(100*r.n/g.base).toFixed(2)+'%',g.note]))
 ])
}
</script>
<template>
<div class="overview">
 <div class="filters">
  <select aria-label="分布城市" v-model="query.city"><option value="">全部城市</option><option v-for="v in options.cities">{{v}}</option></select>
  <select aria-label="分布类型" v-model="query.kind"><option value="">全部类型</option><option v-for="(v,k) in kinds" :value="k">{{v}}</option></select>
  <select aria-label="分布学历" v-model="query.degree"><option value="">全部学历</option><option v-for="v in ['大专','本科','硕士','博士','其他']">{{v}}</option></select>
  <select aria-label="岗位类别" v-model="query.role"><option value="">全部类别</option><option v-for="v in options.roles">{{v}}</option></select>
  <select aria-label="提及技能" v-model="query.skill"><option value="">全部技能</option><option v-for="v in options.skills">{{v}}</option></select>
  <button @click="query=empty()"><RotateCcw :size="15"/>重置</button>
 </div>
 <button v-if="error" class="notice" @click="load">{{error}}</button>
 <div v-else-if="loading" class="stats"><i v-for="n in 4" class="placeholder" style="height:96px"/></div>
 <template v-else-if="data">
  <div class="stats">
   <div class="card" v-for="(label,k) in {total:'符合条件的岗位',employers:'招聘企业',descriptions:'有招聘正文',classified:'已标注类别'}">{{label}}<div><b>{{num(data[k])}}</b></div></div>
  </div>
  <div v-if="data.total" class="board-actions">
   <span>点击分组查看对应岗位。条形长度按组内最高值缩放，百分比按各图分母计算。</span>
   <button class="outline" @click="download"><Download :size="16"/>导出 CSV</button>
   <button class="solid" @click="emit('explore',{...query})">查看岗位 <ArrowRight :size="16"/></button>
  </div>
  <p v-else class="notice">当前筛选没有岗位。请减少筛选条件或重置。</p>
  <div class="plots" v-if="data.total">
   <section class="card" v-for="g in groups" :key="g.field">
    <div class="panel-title"><h2>{{g.name}}</h2><span class="muted">分母 {{num(g.base)}} 个岗位</span></div>
    <Ranking :rows="g.rows" :base="g.base" @pick="v=>drill(g.field,v)"/>
    <p class="legend">{{g.note}}</p>
   </section>
  </div>
 </template>
</div>
</template>
