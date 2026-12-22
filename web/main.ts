import {createApp} from 'vue'
import App from './App.vue'
import './style.css'
import './product.css'
import './dark.css'
createApp(App).mount('#app')

window.addEventListener('storage',event=>{if(event.key==='cl-auth')location.reload()})
// Each document has its own connection, independent of login or tab visibility.
// Browser-native WebSocket pongs keep background pages alive without JS timers.
let pageSocket: WebSocket | undefined
let retry: number | undefined
let attempts = 0
function connectPage(){
  if(pageSocket || retry !== undefined)return
  const protocol=location.protocol==='https:'?'wss:':'ws:'
  const socket=new WebSocket(protocol+'//'+location.host+'/api/page')
  pageSocket=socket
  socket.onopen=()=>{attempts=0}
  socket.onclose=()=>{
    if(pageSocket!==socket)return
    pageSocket=undefined
    if(attempts++<10)retry=window.setTimeout(()=>{
      retry=undefined
      connectPage()
    },Math.min(2000,250*attempts))
  }
}
window.addEventListener('pagehide',()=>{
  window.clearTimeout(retry)
  retry=undefined
  const socket=pageSocket
  pageSocket=undefined
  socket?.close()
})
window.addEventListener('pageshow',connectPage)
connectPage()
