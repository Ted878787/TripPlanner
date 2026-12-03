import { redirect } from '@sveltejs/kit';

// 首頁直接進行程列表，避免維護兩個入口。
export const load = () => {
  throw redirect(307, '/trips');
};
