import Vue from 'vue'
import Router from 'vue-router'

Vue.use(Router)

export default new Router({
  routes: [
    { path: '/waybill/list', component: () => import('@/views/WaybillList.vue') }
  ]
})
