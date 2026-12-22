<script setup lang="ts">
import {fieldLabel,type Row} from './insights'
import {num} from './tools'
defineProps<{rows:Row[],base?:number,numbered?:boolean,relative?:boolean}>()
defineEmits<{pick:[string]}>()
</script>
<template>
<div class="ranking" :class="{numbered}">
 <button v-for="(r,i) in rows" :key="r.label" :title="fieldLabel(r.label)+' · '+num(r.n)+' 个岗位'" @click="$emit('pick',r.label)" :disabled="r.label==='其他'">
  <b v-if="numbered">{{i+1}}</b><span>{{fieldLabel(r.label)}}</span>
  <i><em :style="{width:100*r.n/(relative&&base?base:rows[0].n)+'%'}"/></i><strong>{{num(r.n)}}</strong>
  <span v-if="base" class="rate">{{(100*r.n/base).toFixed(1)}}%</span>
 </button>
 <p v-if="!rows.length" class="muted">这组岗位未提供相关信息</p>
</div>
</template>
