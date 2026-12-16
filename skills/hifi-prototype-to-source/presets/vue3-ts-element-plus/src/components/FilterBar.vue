<template>
  <el-form
    inline
    :model="query"
    :class="['filter-bar', `filter-bar--${variant}`]"
    :style="{ '--filter-bar-columns': String(columns) }"
  >
    <div v-if="visibleFields.length" class="filter-bar__fields">
      <el-form-item
        v-for="f in visibleFields"
        :key="f.prop"
        :class="['filter-bar__item', f.className]"
        :label="f.label"
      >
        <el-input
          v-if="f.type === 'input'"
          :model-value="query[f.prop]"
          :style="fieldStyle(f)"
          :placeholder="f.placeholder"
          clearable
          @update:model-value="onField(f.prop, $event)"
          @keyup.enter="emit('search')"
        />
        <el-select
          v-else-if="f.type === 'select'"
          :model-value="query[f.prop]"
          :style="fieldStyle(f)"
          :placeholder="f.placeholder"
          :filterable="f.filterable ?? false"
          :multiple="f.multiple ?? false"
          :collapse-tags="f.multiple ?? false"
          clearable
          @update:model-value="onField(f.prop, $event)"
        >
          <el-option v-for="o in f.options ?? []" :key="o.value" :label="o.label" :value="o.value" />
        </el-select>
        <el-date-picker
          v-else-if="f.type === 'daterange'"
          :model-value="query[f.prop]"
          type="daterange"
          single-panel
          range-separator="至"
          :value-format="f.valueFormat ?? 'YYYY-MM-DD'"
          :start-placeholder="f.startPlaceholder ?? '开始时间'"
          :end-placeholder="f.endPlaceholder ?? '结束时间'"
          :style="fieldStyle(f)"
          @update:model-value="onField(f.prop, $event)"
        />
        <el-date-picker
          v-else-if="f.type === 'date'"
          :model-value="query[f.prop]"
          type="date"
          :value-format="f.valueFormat ?? 'YYYY-MM-DD'"
          :placeholder="f.placeholder ?? '请选择日期'"
          :style="fieldStyle(f)"
          @update:model-value="onField(f.prop, $event)"
        />
      </el-form-item>
    </div>
    <div class="filter-bar__right">
      <span v-if="$slots.note" class="filter-bar__note"><slot name="note" /></span>
      <el-form-item :class="['filter-bar__item filter-bar__actions', actionsClass]">
        <slot name="actions">
          <el-button
            v-if="hasFields"
            class="filter-bar__query md-btn-query"
            :loading="loading"
            @click="emit('search')"
          >{{ searchText }}</el-button>
          <el-button
            v-if="hasFields"
            class="filter-bar__reset md-btn-reset"
            :disabled="resetDisabled"
            @click="emit('reset')"
          >{{ resetText }}</el-button>
          <button v-if="canCollapse" class="filter-bar__expand" type="button" @click="toggleExpand">
            {{ expanded ? collapseText : expandText }}
          </button>
        </slot>
      </el-form-item>
    </div>
  </el-form>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';

export interface FilterField {
  prop: string;
  label: string;
  type: 'input' | 'select' | 'daterange' | 'date';
  placeholder?: string;
  width?: string;
  options?: { label: string; value: string }[];
  valueFormat?: string;
  startPlaceholder?: string;
  endPlaceholder?: string;
  filterable?: boolean;
  multiple?: boolean;
  className?: string;
}

const props = withDefaults(
  defineProps<{
    fields: FilterField[];
    query: Record<string, any>;
    loading?: boolean;
    resetDisabled?: boolean;
    searchText?: string;
    resetText?: string;
    visibleCount?: number;
    columns?: number;
    variant?: string;
    expandable?: boolean;
    expandText?: string;
    collapseText?: string;
    actionsClass?: string;
  }>(),
  {
    loading: false,
    resetDisabled: false,
    searchText: '查询',
    resetText: '重置',
    visibleCount: 0,
    columns: 3,
    variant: 'default',
    expandable: false,
    expandText: '展开',
    collapseText: '收起',
    actionsClass: '',
  },
);

const emit = defineEmits<{
  (e: 'search'): void;
  (e: 'reset'): void;
  (e: 'update:field', payload: { prop: string; value: any }): void;
  (e: 'update:expanded', v: boolean): void;
}>();

const expanded = ref(false);
const hasFields = computed(() => props.fields.length > 0);
const collapsible = computed(
  () => props.expandable || (props.variant !== 'default' && props.visibleCount === 0 && props.fields.length > props.columns),
);
const canCollapse = computed(() => collapsible.value && props.fields.length > props.columns);
const visibleFields = computed(() => {
  if (collapsible.value && !expanded.value) return props.fields.slice(0, props.columns);
  if (!collapsible.value && props.visibleCount > 0) return props.fields.slice(0, props.visibleCount);
  return props.fields;
});

const DEFAULT_WIDTH: Record<string, string> = { input: '200px', select: '150px', date: '180px', daterange: '360px' };
function fieldStyle(f: FilterField) {
  return { width: props.variant === 'default' ? (f.width ?? DEFAULT_WIDTH[f.type]) : '100%' };
}
function onField(prop: string, value: any) {
  emit('update:field', { prop, value });
}
function toggleExpand() {
  expanded.value = !expanded.value;
  emit('update:expanded', expanded.value);
}
</script>