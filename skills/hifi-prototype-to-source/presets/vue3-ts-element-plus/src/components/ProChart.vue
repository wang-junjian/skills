<template>
  <div ref="el" class="pro-chart" :style="{ height: height + 'px' }"></div>
</template>

<script lang="ts">
export default { __scopeId: 'data-v-1e23f246' };
</script>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue';
import * as echarts from 'echarts';

const props = withDefaults(defineProps<{ option: any; height?: number }>(), { height: 240 });
const emit = defineEmits<{ (e: 'pick', payload: { name: string; seriesName: string; dataIndex: number }): void }>();

const el = ref<HTMLElement | null>(null);
let chart: echarts.ECharts | null = null;
let first = true;
let ro: ResizeObserver | null = null;

function setOption() {
  const c = chart;
  if (!c) return;
  if (first) {
    c.setOption(props.option, true);
    first = false;
  } else {
    c.setOption(props.option);
  }
}

onMounted(() => {
  if (!el.value) return;
  chart = echarts.init(el.value);
  let clicked = false;
  chart.on('click', (p: any) => {
    if (p.componentType === 'series') {
      clicked = true;
      emit('pick', {
        name: String(p.name ?? ''),
        seriesName: String(p.seriesName ?? ''),
        dataIndex: Number(p.dataIndex ?? -1),
      });
    }
  });
  chart.getZr().on('click', () => {
    if (clicked) clicked = false;
    else emit('pick', { name: '', seriesName: '', dataIndex: -1 });
  });
  setOption();
  ro = new ResizeObserver(() => chart?.resize());
  ro.observe(el.value);
});

watch(() => props.option, setOption, { deep: true });

onBeforeUnmount(() => {
  ro?.disconnect();
  ro = null;
  chart?.dispose();
  chart = null;
});
</script>