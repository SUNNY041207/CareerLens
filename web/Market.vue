<script setup lang="ts">
import {ref,onMounted,onUnmounted,watch,nextTick} from 'vue'
import {exportTable} from './insights'
import {num,request} from './tools'
import * as ec from 'echarts/core'
import {BarChart} from 'echarts/charts'
import {GridComponent,TooltipComponent} from 'echarts/components'
import {CanvasRenderer} from 'echarts/renderers'
ec.use([BarChart,GridComponent,TooltipComponent,CanvasRenderer])
defineProps<{options:{regions:string[],industries:string[],degrees:string[]}}>()
const city=ref(''),industry=ref(''),degree=ref(''),period=ref('month')
const left=ref<HTMLDivElement>(),right=ref<HTMLDivElement>()
const graphs:ec.ECharts[]=[]
const data=ref<any>(),error=ref(''),unit:Record<string,string>={month:'月',day:'天',hour:'小时'}
let seq=0
async function update(){
 const id=++seq
 error.value=''
 data.value=undefined
 try{
  const r=await request('/api/market?'+new URLSearchParams({city:city.value,industry:industry.value,degree:degree.value,period:period.value}))
  if(id!==seq)return
  data.value=r
  await nextTick()
  if(id!==seq)return
  graphs.forEach((g,i)=>{
   const a=i?r.experience:r.breakdown
   g.resize()
   g.setOption({tooltip:{trigger:'axis',renderMode:'richText',formatter:(p:any)=>{const item=a[p[0].dataIndex];return item.label+'\n中位数 '+num(item.value)+' 元/'+unit[period.value]+'\n样本 '+num(item.n)+' 条'}},
    grid:{left:10,top:5,bottom:10,right:66,containLabel:true},xAxis:{type:'value',show:false},
    yAxis:{type:'category',inverse:true,data:a.map((d:any)=>d.label),axisLabel:{width:108,overflow:'truncate',color:getComputedStyle(document.documentElement).getPropertyValue('--muted')},axisTick:{show:false},axisLine:{show:false}},
    series:[{type:'bar',barWidth:15,data:a.map((d:any)=>d.value),itemStyle:{color:i?'#6488cc':'#12a08c',borderRadius:[0,5,5,0]},label:{show:true,position:'right',color:getComputedStyle(document.documentElement).getPropertyValue('--ink'),formatter:(p:any)=>num(p.value)}}]},true)
  })
 }catch(e){error.value=String(e)}
}
function download(){
 const r=data.value
 exportTable('薪资分析',[
  ['来源','地区','行业','学历','计薪单位','维度','组名','样本量','中位数','下四分位','上四分位'],
  ...[['整体','全部',r.n,r.median,r.p25,r.p75],
    ...r.breakdown.map((x:any)=>[industry.value?'地区':'行业',x.label,x.n,x.value,'','']),
    ...r.experience.map((x:any)=>['经验',x.label,x.n,x.value,'',''])]
    .map(row=>['BOSS 历史样本',city.value,industry.value,degree.value,unit[period.value],...row])
 ])
}
function resize(){graphs.forEach(g=>g.resize())}
onMounted(()=>{graphs.push(ec.init(left.value!),ec.init(right.value!));window.addEventListener('resize',resize);update()})
onUnmounted(()=>{seq++;graphs.forEach(g=>g.dispose());window.removeEventListener('resize',resize)})
watch([city,industry,degree,period],update)
</script>
<template>
<div class="market">
 <div class="filters">
  <select v-model="city" aria-label="样本地区"><option value="">全部地区</option><option v-for="c in options.regions">{{c}}</option></select>
  <select v-model="industry" aria-label="行业"><option value="">全部行业</option><option v-for="t in options.industries">{{t}}</option></select>
  <select v-model="degree" aria-label="样本学历"><option value="">全部学历</option><option v-for="t in options.degrees">{{t}}</option></select>
  <select v-model="period" aria-label="计薪方式"><option value="month">月薪</option><option value="day">日薪</option><option value="hour">时薪</option></select>
  <button class="outline" @click="download" :disabled="!data?.n">导出 CSV</button>
  <button class="solid" @click="city='';industry='';degree='';period='month'">重置筛选</button>
 </div>
 <div class="stats" v-if="data"><div class="card" v-for="(title,k) in {n:'有效样本',median:'薪资中位数',p25:'下四分位数',p75:'上四分位数'}">{{title}}<div><b>{{num(data[k])}}</b> {{k==='n'?'条':'元 / '+unit[period]}}</div></div></div>
 <p v-if="error||data?.n===0" class="notice">{{error||'当前条件没有有效样本，请更换筛选条件。'}}</p>
 <div class="graphs" v-show="data?.n&&!error">
  <div class="card"><h3>{{industry?'地区':'行业'}}薪资中位数</h3><div ref="left"></div></div>
  <div class="card"><h3>不同经验要求的薪资中位数</h3><div ref="right"></div></div>
 </div>
 <p class="notice">来源 · BOSS 直聘历史样本，共 109,986 条。薪资按广告区间中点统计，不含额外薪资月数。图表按样本数取前 8 组，悬停可查看样本量。各地区采样数量受限，结果仅描述本样本。</p>
</div>
</template>
