<script setup lang="ts">
defineProps<{name:string}>()
</script>
<template>
 <span class="brand" v-if="name==='字节跳动'"><svg viewBox="0 0 36 36" width="78%"><path d="M4 9l5 2v17l-5-2z" fill="#217bf3"/><path d="M12 4l5 2v26l-5-2z" fill="#22c5cd"/><path d="M20 10l5-2v22l-5 2z" fill="#1166dc"/><path d="M28 7l5-2v21l-5 2z" fill="#25c7b7"/></svg></span>
 <span v-else-if="name==='阿里巴巴'" class="brand ali">阿里</span>
 <span v-else-if="name==='腾讯'" class="brand ten">腾讯</span>
 <span v-else-if="name==='美团'" class="brand mt">美团</span>
 <span v-else-if="name==='联想'" class="brand" style="background:#e83127;color:white;font-size:12px;letter-spacing:-.5px">Lenovo</span>
 <span v-else-if="name==='小红书'" class="brand" style="background:#ff2450;color:white;font-size:12px">小红书</span>
 <span v-else-if="name==='韶音'" class="brand" style="background:#252729;color:white;font-size:10px;font-style:italic">SHOKZ</span>
 <span v-else class="brand" :style="{background:['#e7edff','#edebff','#e5f5ef','#fff1e7'][(name||'0').charCodeAt(0)%4]}">{{name?.slice(0,2)}}</span>
</template>
