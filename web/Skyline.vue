<script setup lang="ts">
// Deterministic silhouettes keep the skyline stable between visits.
const towers=[
 [80,23,49],[106,26,63],[136,31,55],[180,29,91],[216,32,71],[258,15,57],
 [274,27,106],[318,32,92],[362,22,114],[394,31,80],[433,27,143],
 [474,25,83],[508,27,117],[537,28,96],[577,31,149],[612,32,102],[649,24,70]
]
</script>
<template>
<svg class="sky" viewBox="0 0 660 300" fill="none" aria-hidden="true">
 <defs>
  <linearGradient id="glass" x2=".25" y2="1"><stop stop-color="#43acb1"/><stop offset="1" stop-color="#c0f6e7"/></linearGradient>
  <linearGradient id="facet" x2="0" y2="1"><stop stop-color="#097d89"/><stop offset="1" stop-color="#5acbb8"/></linearGradient>
  <linearGradient id="water" x2="0" y2="1"><stop stop-color="#60c5bf"/><stop offset="1" stop-color="#dcfaf0"/></linearGradient>
  <linearGradient id="wing" x2=".6" y2=".9"><stop stop-color="#78ead9"/><stop offset="1" stop-color="#00a79c"/></linearGradient>
  <pattern id="lines" width="5" height="6" patternUnits="userSpaceOnUse"><path d="M0 0H5 M0 0V6" stroke="#effffc" stroke-width=".8"/></pattern>
 </defs>
 <circle cx="429" cy="147" r="104" fill="#f7fff5" opacity=".63"/>
 <g stroke="#fff" stroke-width="1.3" opacity=".8">
  <circle cx="429" cy="147" r="125"/><circle cx="429" cy="147" r="158" stroke-dasharray="3 7"/>
  <path d="M84 91H201 M124 85H171 M498 48H575 M547 42H606 M263 157H360"/>
 </g>
 <path d="M0 241Q100 162 177 206T378 189T569 166T690 116V273H0Z" fill="#89cec9" opacity=".46"/>
 <g fill="#8acfc9" opacity=".65"><rect v-for="n in 40" :x="18*n-9" :y="230-n%7*10" width="17" :height="32+n%7*10"/></g>
 <g v-for="[x,w,h] in towers" :transform="'translate('+x+' '+(262-h)+')'">
  <path :d="'M0 0l'+w+' -5v'+(h+5)+'H0Z'" fill="url(#glass)"/>
  <rect :width="w" :height="h" fill="url(#lines)" opacity=".6"/>
  <path :d="'M'+w+' -5l8 5v'+h+'h-8Z'" fill="url(#facet)" opacity=".7"/>
 </g>
 <g fill="url(#glass)">
  <path d="M335 261V138l25-17v140Z"/><path d="M355 261V164l23-10v107Z" fill="url(#facet)"/>
  <path d="M389 258L393 155 410 66 427 155 433 258Z"/>
  <path d="M410 66L420 158 423 258H436L427 155Z" fill="url(#facet)"/>
  <path d="M397 257L400 150 410 66 417 150 419 257Z" fill="url(#lines)"/>
  <path d="M460 259L470 117 500 134 503 259Z"/><path d="M460 259L470 117 478 125 480 259Z" fill="url(#facet)"/>
  <path d="M483 259L481 127 500 134 503 259Z" fill="url(#lines)"/>
  <path d="M548 250L549 117 570 93 573 250Z"/><path d="M570 93L579 105 579 251H570Z" fill="url(#facet)"/>
 </g>
 <path d="M0 263Q76 226 191 250T400 249T680 247V300H0Z" fill="url(#water)"/>
 <path d="M0 280Q135 255 256 269T480 274T680 260" stroke="white" opacity=".9" stroke-width="2"/>
 <g stroke="#edfffc" stroke-linecap="round" opacity=".86"><path v-for="n in 44" :d="'M'+(n*97%650)+' '+(260+n*7%40)+'h'+(n*13%62)"/></g>
 <path d="M0 281C102 186 272 241 356 263S554 270 674 201" stroke="#309e96" stroke-width="9"/>
 <path d="M0 278C102 183 272 238 356 260S554 267 674 198" stroke="#f4fffd" stroke-width="6"/>
 <path d="M22 179C160 229 247 106 179 121S199 241 317 83" stroke="#15988b" stroke-width="2" stroke-dasharray="6 7" stroke-linecap="round"/>
 <g transform="translate(260 17) rotate(-8 65 54)">
  <path d="M0 40L130 0 53 57Z" fill="#fff"/>
  <path d="M53 57L130 0 48 96Z" fill="#007d7f"/>
  <path d="M48 96L71 71 63 61Z" fill="#4bc8b8"/>
  <path d="M62 62L130 0 101 91Z" fill="url(#wing)"/>
  <path d="M0 40L130 0 53 57Z" fill="url(#wing)" opacity=".53"/>
 </g>
 <g stroke="#198f89" stroke-width="2" stroke-linecap="round" opacity=".8">
   <path d="M484 78l9 3 8-7M508 62l6 2 5-5M206 67l7 2 6-5"/>
 </g>
</svg>
</template>

