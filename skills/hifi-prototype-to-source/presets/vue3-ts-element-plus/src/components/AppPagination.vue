<template>
  <el-pagination
    :current-page="current"
    @update:current-page="onCurrent"
    :page-size="pageSize"
    @update:page-size="onSize"
    :total="total"
    :page-sizes="pageSizes"
    :layout="layout"
    :pager-count="Math.max(5, pagerCount)"
    :size="size"
    @current-change="emit('page-change', $event)"
    @size-change="emit('size-change', $event)"
  />
</template>

<script setup lang="ts">
import { computed } from 'vue';

const props = withDefaults(
  defineProps<{
    total?: number;
    page?: number;
    currentPage?: number;
    pageSize?: number;
    pageSizes?: number[];
    layout?: string;
    pagerCount?: number;
    size?: string;
  }>(),
  {
    page: 1,
    currentPage: 1,
    pageSize: 10,
    pageSizes: () => [10, 20, 50, 100],
    layout: 'total, sizes, prev, pager, next, jumper',
    pagerCount: 7,
    size: 'default',
  },
);

const emit = defineEmits<{
  (e: 'update:page', v: number): void;
  (e: 'update:currentPage', v: number): void;
  (e: 'update:pageSize', v: number): void;
  (e: 'page-change', v: number): void;
  (e: 'size-change', v: number): void;
}>();

const current = computed({
  get: () => props.currentPage ?? props.page,
  set: (v: number) => {
    emit('update:page', v);
    emit('update:currentPage', v);
  },
});

function onCurrent(v: number) {
  current.value = v;
}
function onSize(v: number) {
  emit('update:pageSize', v);
}
</script>