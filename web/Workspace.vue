<script setup lang="ts">
import DataCenter from './DataCenter.vue'
import {Database} from 'lucide-vue-next'
import {ref,computed} from 'vue'
import {FileText,Bookmark,ArrowRight,ShieldCheck,Sparkles,History,Upload,LogOut} from 'lucide-vue-next'
import {action,sync,me,legacy,track,remove,type Profile} from './member'
import {num,request} from './tools'
defineProps<{revision:number;cities:string[],model:string}>()
const emit=defineEmits<{open:[string],browse:[],logout:[],updated:[]}>()
interface Match {
  job_id:string;title:string;company:string;score:number;similarity:number;education:string
  cities:string[];hits:string[];missing:string[];quotes:Record<string,string>
}
interface Report {
  id:number;skills:string[];total:number;candidates:number;items:Match[];gaps:[string,number][]
  turns:{question:string;answer:string}[]
}
const newProfile=():Profile=>({resume:'',target:'',kind:'',city:''})
const profile=ref({...me.profile||newProfile()})
const account=ref({username:'',password:''}),register=ref(false)
const tab=ref(0),busy=ref(''),notice=ref(''),failed=ref(false),stage=ref('')
const report=ref<Report>(),question=ref('')
const stages=['收藏','已投递','面试','已获录用','已结束']
const kinds:Record<string,string>={intern:'实习',campus:'校招',social:'社招'}
const editor=ref({job_id:'',stage:'',note:''})
const jobs=computed(()=>me.jobs.filter(j=>!stage.value||stage.value===j.stage))
const old=computed(()=>legacy.filter(id=>!me.jobs.some(j=>j.job_id===id)))
const date=(s:string)=>new Date(s.replace(' ','T')+'Z').toLocaleString('zh-CN',{hour12:false})
function change(i:number){tab.value=i;notice.value='';failed.value=false}
defineExpose({change})
async function run(label:string,fn:()=>Promise<void>,msg=''){
  if(busy.value)return
  busy.value=label;failed.value=false;notice.value=''
  try{await fn();notice.value=msg}
  catch(e){failed.value=true;notice.value=e instanceof Error?e.message:String(e)}
  finally{busy.value=''}
}
function enter(){
  run('正在验证账号',async()=>{
    await action('account/'+(register.value?'register':'login'),account.value)
    localStorage.setItem('cl-auth',String(Date.now()));account.value.password=''
    await sync()
  })
}
function leave(){
  run('正在退出',async()=>{await action('logout');localStorage.setItem('cl-auth',String(Date.now()));emit('logout');await sync()})
}
function importFile(e:Event){
  const input=e.target as HTMLInputElement
  const file=input.files?.[0];input.value=''
  if(!file)return
  if(profile.value.resume&&!confirm('用文件中的文本替换编辑框内容？'))return
  run('正在解析文件',async()=>{
    const fd=new FormData();fd.append('file',file)
    profile.value.resume=(await action('parse',fd)).text
  },'已提取文字，请核对排版和个人信息。')
}
function clear(){
  if(!confirm('删除已保存的简历、所有推荐报告和追问？收藏与进度会保留。'))return
  run('正在清除',async()=>{
    await action('profile',undefined,'DELETE')
    profile.value=newProfile();report.value=undefined;question.value='';await sync()
  },'已清除简历、报告和追问。')
}
function generate(){
  run('正在检索岗位并计算相似度',async()=>{
    report.value=await action('recommend',profile.value)
    await sync();change(1);question.value=''
  })
}
function load(id:number){
  run('读取报告',async()=>{report.value=await request('/api/me/reports/'+id);question.value='';change(1)})
}
function ask(){
  const r=report.value
  if(!r)return
  run('本机模型正在回答',async()=>{
    r.turns.push(await action('ask',{report_id:r.id,question:question.value}))
    question.value=''
  })
}
function migrate(){
  run('导入浏览器收藏',async()=>{
    for(const id of old.value)await action('track',{job_id:id})
    await sync()
  },'已导入此账号。原有浏览器数据保留。')
}
</script>
<template>
<div class="desk">
 <div v-if="!me.user" class="auth card">
  <div class="welcome">
    <ShieldCheck :size="34"/><h2>你的本地求职档案</h2>
    <p>在这台电脑上保存简历和岗位，随时回看推荐依据，跟踪从收藏到面试的每一步。</p>
    <button @click="emit('browse')">继续浏览公开岗位 <ArrowRight :size="16"/></button>
  </div>
  <form class="stack" @submit.prevent="enter">
   <h2>{{register?'创建本机账号':'登录职镜'}}</h2>
   <label>用户名<input required minlength="2" maxlength="32" autocomplete="username" v-model.trim="account.username" placeholder="2–32 位中文、字母、数字、横线或下划线"/></label>
   <label>密码<input type="password" minlength="8" maxlength="128" required v-model="account.password" :autocomplete="register?'new-password':'current-password'" placeholder="至少 8 个字符"/></label>
   <button class="solid" :disabled="!!busy">{{register?'注册并登录':'登录'}}</button>
   <button class="link" type="button" @click="register=!register;notice=''">{{register?'已有账号，返回登录':'没有账号？免费注册'}}</button>
   <p v-if="notice||busy" role="status" :class="{failed}">{{busy||notice}}</p>
  </form>
 </div>
 <template v-else>
  <div class="bar card">
   <button v-for="(label,i) in ['个人简历','推荐报告','投递进度']" :class="{on:tab===i}" @click="change(i)">
    <component :is="[FileText,Sparkles,History][i]" :size="17"/>{{label}}
   </button>
   <button v-if="me.owner" :class="{on:tab===3}" @click="change(3)"><Database :size="17"/>数据更新</button>
   <button class="out" @click="leave" :disabled="!!busy"><LogOut :size="15"/>{{me.user}} · 退出</button>
  </div>
  <div role="status" v-if="notice||busy" :class="{failed}" class="message">{{busy||notice}}</div>
  <div class="columns" v-if="tab===0">
   <div class="card stack">
    <div class="row"><h2>简历与项目经历</h2><label class="upload"><Upload :size="16"/>导入文件<input :disabled="!!busy" type="file" accept=".pdf,.docx,.txt" @change="importFile"/></label></div>
    <p>支持 5 MB 以内的文字版 PDF、DOCX 和 UTF-8 TXT。导入只提取文本，请先移除联系方式等敏感信息。</p>
    <textarea aria-label="简历内容" v-model="profile.resume" maxlength="20000" rows="13" placeholder="粘贴你的真实经历，写清楚使用的技术、承担的工作和结果。"></textarea>
    <div class="row"><p>{{num(profile.resume.length)}} / 20,000 字符</p>
    <button class="outline" :disabled="!profile.resume.trim()||!!busy" @click="run('正在保存',async()=>{await action('profile',profile,'PUT');await sync()},'简历及求职意向已保存到本机。')">保存简历与意向</button></div>
   </div>
   <div class="card stack">
    <h2>求职意向</h2>
    <label>岗位方向<input v-model.trim="profile.target" placeholder="如 数据分析，可留空" maxlength="100"/></label>
    <label>意向城市<select v-model="profile.city"><option value="">全部城市</option><option v-for="c in cities">{{c}}</option></select></label>
    <label>招聘类型<select v-model="profile.kind"><option value="">不限类型</option><option v-for="(label,key) in kinds" :value="key">{{label}}</option></select></label>
    <button class="solid" :disabled="!!busy||!profile.resume.trim()" @click="generate"><Sparkles :size="17"/>生成推荐报告</button>
    <p>生成后自动保存报告和识别出的技能。只有点击“保存简历与意向”才会存储简历全文。本机数据库未加密。</p>
    <button v-if="me.profile||me.reports.length" class="danger" :disabled="!!busy" @click="clear">清除简历、报告和追问</button>
   </div>
  </div>
  <div v-else-if="tab===1" class="columns reports">
   <div class="card stack">
    <h3>最近的报告</h3>
    <button v-for="r in me.reports" class="history" :class="{on:report?.id===r.id}" @click="load(r.id)" :disabled="!!busy">{{r.query}}<p>{{date(r.created_at)}}</p></button>
    <button class="outline" @click="change(0)">新建匹配</button>
   </div>
   <div v-if="!report" class="card stack"><h2>{{me.reports.length?'选择一份历史报告':'还没有推荐报告'}}</h2><p>从个人简历页填写经历和求职意向即可生成。</p></div>
   <div class="stack results" v-else>
    <div class="card stack">
     <h2>为你筛选了 {{report.items.length}} 个岗位</h2>
     <p>符合意向且有正文的岗位 {{num(report.total)}} 个，按技能重合数、观测时间选取 {{report.candidates}} 个进行文本比较。每家公司最多展示 2 个。</p>
     <div>简历提及 · {{report.skills.join('、')||'未命中词典，仅使用文本相似度'}}</div>
     <div v-if="report.gaps.length">推荐中常见、简历未提及 <strong v-for="g in report.gaps"> {{g[0]}} × {{g[1]}}　</strong></div>
     <p>排序分由技能重合度（60%）与文本相似度（40%）组成，无技能时仅用文本。分数仅供本次排序，不代表录用概率。未提及的词不一定是硬性要求。</p>
     <p v-if="!report.items.length">未找到足够的匹配依据。可缩短岗位方向、放宽城市限制，或补充项目经历。</p>
    </div>
    <div v-for="(j,i) in report.items" class="card stack" :key="j.job_id">
     <div class="row"><h3>[{{i+1}}] {{j.title}}</h3><strong>排序分 {{j.score}}</strong></div>
     <p>{{j.company}} · {{j.cities?.join(' / ')||'地点待确认'}} · {{j.education||'学历待确认'}}</p>
     <div><strong>共同提及</strong>　{{j.hits.join('、')||'无词典重合'}}　 ·　文本相似度 {{j.similarity}}%</div>
     <details v-if="Object.keys(j.quotes).length"><summary>查看岗位原句与未提及技能</summary>
       <p v-for="(quote,skill) in j.quotes"><strong>{{skill}} · {{j.hits.includes(skill)?'共同提及':'简历未提及'}}</strong>　{{quote}}</p>
     </details>
     <div class="row"><button class="link" @click="emit('open',j.job_id)">查看岗位 <ArrowRight :size="15"/></button>
      <button v-if="me.jobs.some(k=>k.job_id===j.job_id)" @click="change(2)">查看进度</button>
      <button class="outline" v-else :disabled="!!busy" @click="run('收藏岗位',()=>track(j.job_id),'已加入投递进度')"><Bookmark :size="16"/>收藏</button>
     </div>
    </div>
    <form v-if="report.items.length" class="card stack" @submit.prevent="ask">
     <h2>向本地模型追问</h2>
     <p>仅参考报告前 3 个岗位的原文片段、重合技能和最近两轮对话。回答随报告保存，请核对引用。{{model?'':'本机模型未启动。'}}</p>
     <div class="turn" v-for="turn in report.turns"><strong>{{turn.question}}</strong><p>{{turn.answer}}</p></div>
     <input aria-label="报告追问" v-model.trim="question" maxlength="500" placeholder="例如，前两个岗位在面试准备上有什么不同？"/>
     <button class="solid" :disabled="!!busy||!model||!question">{{busy||'发送问题'}}</button>
    </form>
   </div>
  </div>
  <DataCenter :revision="revision" v-else-if="tab===3&&me.owner" @updated="emit('updated')"/>
  <div v-else class="stack">
   <div class="bar card">
    <button v-for="s in ['',...stages]" :class="{on:s===stage}" @click="stage=s">{{s||'全部'}} {{me.jobs.filter(j=>!s||s===j.stage).length}}</button>
    <button v-if="old.length" @click="migrate">导入此浏览器旧收藏（{{old.length}}）</button>
   </div>
   <div class="card stack" v-if="!jobs.length"><h3>这个阶段还没有记录</h3><button class="outline" @click="emit('browse')">去探索岗位</button></div>
   <div class="card stack" v-for="j in jobs" :key="j.job_id">
    <div class="row"><h3>{{j.title}} · {{j.company}}</h3><strong>{{j.stage}}</strong></div>
    <p>仅记录个人进度，不会自动向企业投递。最近更新 {{date(j.updated_at)}}</p>
    <div class="timeline"><span v-for="e in j.events">{{e.stage}} · {{date(e.created_at)}}</span></div>
    <template v-if="editor.job_id===j.job_id">
     <select aria-label="投递阶段" v-model="editor.stage"><option v-for="s in stages">{{s}}</option></select>
     <textarea v-model="editor.note" placeholder="填写投递渠道、面试安排或复盘" maxlength="2000" rows="3"></textarea>
     <div class="row"><button @click="editor.job_id=''">取消</button>
      <button class="solid" :disabled="!!busy" @click="run('更新中',async()=>{await track(j.job_id,editor.stage,editor.note);editor.job_id=''},'已更新进度')">保存进度</button></div>
    </template>
    <template v-else>
     <p v-if="j.note" style="white-space:pre-wrap">{{j.note}}</p>
     <div class="row"><button class="link" @click="emit('open',j.job_id)">查看岗位</button>
      <button class="danger" :disabled="!!busy" @click="run('移除中',()=>remove(j.job_id))">移除</button>
      <button class="outline" @click="editor={...j}">更新进度</button></div>
    </template>
   </div>
  </div>
 </template>
</div>
</template>
