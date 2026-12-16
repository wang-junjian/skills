<script lang="ts">
export default { __scopeId: 'data-v-8d23844d' };
</script>

<script setup lang="ts">
import { computed } from 'vue';
import { SVG_ICONS } from '@/assets/icons';

const props = defineProps<{ name?: string; size?: number | string }>();
const html = computed(() => (props.name ? SVG_ICONS[props.name] ?? '' : ''));
</script>

<template>
  <span class="svg-host" v-html="html"></span>
</template>