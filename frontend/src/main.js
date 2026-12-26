import { createApp } from 'vue'
import { createPinia } from 'pinia'

import App from './app.vue'
import router from './router'
import { registerRouter } from './utils/router_holder'
// 原型的设计系统（配色令牌 + 基础组件 + 外壳）与反馈类样式
import './styles/theme.css'
import './styles/shell.css'
import './styles/feedback.css'

// Pinia 先于路由安装：路由守卫在首次导航时就要读取登录态
createApp(App).use(createPinia()).use(router).mount('#app')
registerRouter(router)
