import { ElMessage } from 'element-plus';

type MsgType = 'info' | 'success' | 'warning' | 'error';

const BASE = { duration: 5000, offset: 20, grouping: true, customClass: 'app-message' };

/** 全局轻提示（与原型行为一致：5s、offset 20、grouping、app-message 样式） */
export function notify(message: string, type: MsgType = 'info') {
  ElMessage({ ...BASE, message, type });
}

/** 原型中的 xC：信息提示 */
export const xC = (message: string) => notify(message, 'info');
export const xSuccess = (message: string) => notify(message, 'success');
export const xWarning = (message: string) => notify(message, 'warning');
export const xError = (message: string) => notify(message, 'error');