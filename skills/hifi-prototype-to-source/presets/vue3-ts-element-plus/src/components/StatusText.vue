<template>
  <span :class="classes">{{ label }}</span>
</template>

<script lang="ts">
export default { __scopeId: 'data-v-3f2d06f7' };
</script>

<script setup lang="ts">
import { computed } from 'vue';

const props = withDefaults(
  defineProps<{
    label?: string;
    tone?: string;
    dot?: boolean;
    pill?: boolean;
  }>(),
  { tone: 'info', dot: true, pill: false },
);

const classes = computed(() => [
  'status-text',
  [
    `status-text--${props.tone}`,
    { 'status-text--plain': !props.dot || props.pill, 'status-text--pill': props.pill },
  ],
]);
</script>