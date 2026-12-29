<template>
  <table>
    <tr v-for="item in rows" :key="item.id" :id="'row-' + item.id">
      <td>{{ item.no }}</td>
    </tr>
  </table>
</template>

<script>
export default {
  props: { rows: { type: Array, default: () => [] } }
}
</script>
