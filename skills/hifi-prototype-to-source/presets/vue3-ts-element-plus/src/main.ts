import { createApp } from 'vue';
import { createPinia } from 'pinia';
import ElementPlus from 'element-plus';
import 'element-plus/dist/index.css';
import zhCn from 'element-plus/es/locale/lang/zh-cn';
import App from './App.vue';
import router from './router';
import './styles/prototype.css';

document.body.classList.add('operations-app');

// 如原型覆盖了 Element Plus 文案/行为（例：分页跳转文案），在这里与原型对齐
const locale: typeof zhCn = {
  ...zhCn,
  el: {
    ...zhCn.el,
    pagination: { ...zhCn.el.pagination, goto: '跳至' },
  },
};

createApp(App).use(createPinia()).use(router).use(ElementPlus, { locale }).mount('#app');
