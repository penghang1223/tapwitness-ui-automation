<template>
  <div>
    <input
      v-model="keyword"
      data-testid="waybill.list.keyword"
      placeholder="运单号"
    />
    <button data-testid="waybill.list.submit" @click="search">查询</button>
    <p v-if="total === 0" data-testid="waybill.list.empty">暂无数据</p>
    <waybill-table :rows="rows" />
  </div>
</template>

<script>
import WaybillTable from '@/components/Table.vue'

export default {
  components: { WaybillTable },
  data() {
    return { keyword: '', total: 2, rows: [] }
  },
  methods: {
    search() {
      this.total = this.rows.length
    }
  }
}
</script>
