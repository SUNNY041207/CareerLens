<script setup lang="ts">
import {computed,ref,watch} from 'vue'
import {ArrowRight,Download,MapPin} from 'lucide-vue-next'
import {num,request} from './tools'
import {type Criteria,type Overview,kinds,exportTable} from './insights'
import Ranking from './Ranking.vue'
const props=defineProps<{options:{stats:{observed:string;batch:number};cities:string[],roles:string[],skills:string[]}}>()
const emit=defineEmits<{explore:[Criteria]}>()
const cities=ref(['深圳','杭州'])
const kind=ref('intern'),role=ref(''),skill=ref(''),degree=ref('')
const busy=ref(false),error=ref(''),results=ref<Overview[]>([])
const filters=computed(()=>({kind:kind.value,role:role.value,skill:skill.value,degree:degree.value}))
const metricLabels={total:'符合条件的岗位',employers:'招聘企业',descriptions:'有正文的岗位'}
let ticket=0
async function load(){
 const seq=++ticket
 busy.value=true;error.value=''
 try{
  const data=await Promise.all(cities.value.map(city=>request('/api/overview?'+new URLSearchParams({...filters.value,city}))))
  if(ticket===seq)results.value=data
 }catch{if(ticket===seq)error.value='无法读取对比数据，请重试'}
 finally{if(ticket===seq)busy.value=false}
}
watch([cities,filters],load,{deep:true,immediate:true})
function show(city:string,label=''){
 const f:Criteria={...filters.value,city}
 if(label&&f.skill&&label!==f.skill)f.alsoSkill=label
 else if(label)f.skill=label
 emit('explore',f)
}
function download(){
 const table:(string|number)[][]=[['观测日','数据版本','城市','类型','学历','岗位类别','筛选技能','统计项','数量','占有正文岗位比例']]
 results.value.forEach((d,i)=>{
  const row=[props.options.stats.observed,'V'+props.options.stats.batch,cities.value[i],kinds[kind.value]||'全部',degree.value,role.value,skill.value]
  for(const [k,label] of Object.entries(metricLabels))table.push([...row,label,d[k as keyof typeof metricLabels],''])
  d.skills.forEach(v=>table.push([...row,'提及 '+v.label,v.n,(v.n/d.descriptions*100).toFixed(1)+'%']))
 })
 exportTable('城市对比',table)
}
</script>
<template>
<section class="overview">
 <div class="filters">
  <select v-model="kind" aria-label="对比类型"><option value="">全部类型</option><option v-for="(v,k) in kinds" :value="k">{{v}}</option></select>
  <select v-model="degree" aria-label="对比学历"><option value="">全部学历</option><option v-for="v in ['大专','本科','硕士','博士','其他']">{{v}}</option></select>
  <select v-model="role" aria-label="对比岗位类别"><option value="">全部类别</option><option v-for="v in options.roles">{{v}}</option></select>
  <select v-model="skill" aria-label="对比技能"><option value="">全部技能</option><option v-for="v in options.skills">{{v}}</option></select>
  <button :disabled="busy||!!error" @click="download"><Download :size="15"/>导出 CSV</button>
 </div>
 <p class="legend">两地采用相同筛选条件。跨城岗位在两地各计一次。条形长度表示技能提及率，以当地有正文的岗位为分母，点击技能可查看岗位。</p>
 <div class="plots compare-grid">
  <section class="card" v-for="(city,i) in cities" :key="i">
   <div class="panel-title">
    <label class="line"><MapPin :size="19"/><select :aria-label="'对比城市'+(i+1)" v-model="cities[i]">
     <option v-for="v in options.cities" :disabled="v===cities[1-i]">{{v}}</option>
    </select></label>
    <button v-if="!busy&&!error&&results[i]?.total" class="more" @click="show(city)">查看岗位<ArrowRight :size="16"/></button>
   </div>
   <button v-if="error" class="notice" @click="load">{{error}}</button>
   <div v-else-if="busy" class="skeleton"><i class="placeholder" v-for="x in 3"/></div>
   <template v-else-if="results[i]">
    <div class="city-metrics">
      <div v-for="(label,k) in metricLabels"><span>{{label}}</span><b>{{num(results[i][k])}}</b></div>
    </div>
    <h3>{{skill?'共同提及的技能':'高频技能'}}</h3>
    <Ranking relative :rows="results[i].skills" :base="results[i].descriptions" @pick="s=>show(city,s)"/>
   </template>
  </section>
 </div>
</section>
</template>
