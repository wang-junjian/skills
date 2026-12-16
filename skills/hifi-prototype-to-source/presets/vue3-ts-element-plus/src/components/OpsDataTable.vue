<script lang="ts">
import {
  computed,
  defineComponent,
  h,
  nextTick,
  onBeforeUnmount,
  onMounted,
  ref,
  watch,
  type PropType,
  type VNode,
} from 'vue';
import { ElTable, ElTableColumn } from 'element-plus';

export interface OpsColumn {
  key: string;
  label: string;
  prop?: string;
  width?: number | string;
  minWidth?: number | string;
  align?: string;
  fixed?: string | boolean;
  formatter?: (row: any, index: number) => any;
  showOverflowTooltip?: boolean;
  headerClassName?: string;
  className?: string;
  style?: any;
  [k: string]: any;
}

const ACTION_KEYS = ['ops', 'actions', 'operation', 'operate'];
const INDEX_KEYS = ['index', 'pick', 'selection'];
const MIN_FLEX_WIDTH = 72;
const DEFAULT_FLEX_WIDTH = 80;
const ACTION_MIN = 96;
const ACTION_DEFAULT = 120;
const ACTION_PADDING = 12;

function parsePx(v: unknown): number | undefined {
  if (typeof v === 'number') return v > 0 ? v : undefined;
  if (typeof v === 'string') {
    const t = v.trim();
    if (t.endsWith('%')) return undefined;
    const n = Number.parseFloat(t);
    return Number.isFinite(n) && n > 0 ? n : undefined;
  }
  return undefined;
}
function flexMinWidth(col: { minWidth?: number | string; width?: number | string }) {
  return Math.max(MIN_FLEX_WIDTH, parsePx(col.minWidth) ?? parsePx(col.width) ?? DEFAULT_FLEX_WIDTH);
}
function fallbackActionWidth(width?: number | string, minWidth?: number | string) {
  if (!(typeof width === 'string' && width.trim().endsWith('%'))) {
    const w = parsePx(width);
    if (w !== undefined) return Math.max(ACTION_MIN, Math.round(w));
  }
  const m = typeof minWidth === 'string' && minWidth.trim().endsWith('%') ? undefined : parsePx(minWidth);
  return m === undefined ? ACTION_DEFAULT : Math.max(ACTION_MIN, Math.round(m));
}

export default defineComponent({
  name: 'OpsDataTable',
  props: {
    rows: { type: Array as PropType<any[]>, default: () => [] },
    columns: { type: Array as PropType<OpsColumn[]>, default: () => [] },
    rowKey: { type: [String, Function] as PropType<string | ((row: any, index: number) => any)>, default: 'id' },
    emptyText: { type: String, default: '暂无数据' },
    emptyClassName: { type: String, default: 'md-empty' },
    rowClassName: { type: [String, Function] as PropType<string | ((row: any, index: number) => string)>, default: '' },
    clickableRows: { type: Boolean, default: false },
    selectable: { type: Boolean, default: false },
    overflowTooltip: { type: Boolean, default: true },
    fixActionColumn: { type: Boolean, default: true },
  },
  emits: ['row-click', 'selection-change'],
  setup(props, { emit, attrs, slots }) {
    const tableRef = ref<any>(null);
    const widthState = ref<Record<string, number>>({});
    const actionWidth = ref<number | undefined>(undefined);

    function applyWidthState(col: OpsColumn): OpsColumn {
      const key = col.prop || col.key || '';
      if (!key || ACTION_KEYS.includes(key) || INDEX_KEYS.includes(key) || col.fixed === 'right') return col;
      const w = widthState.value[key];
      if (w === undefined) return { ...col, width: undefined, minWidth: flexMinWidth(col) };
      return { ...col, width: w, minWidth: undefined };
    }

    const processed = computed(() =>
      props.columns.map((c) => {
        const base: OpsColumn = {
          key: c.key,
          label: c.label,
          prop: c.prop || c.key,
          width: c.width,
          minWidth: c.minWidth,
          align: c.align,
          fixed: c.fixed,
          headerClassName: c.headerClassName,
          className: c.className,
          style: c.style,
          showOverflowTooltip: c.showOverflowTooltip ?? props.overflowTooltip,
          column: c,
        };
        return applyWidthState(base);
      }),
    );

    const actionKey = computed(() => {
      if (!props.fixActionColumn) return '';
      const last = processed.value[processed.value.length - 1];
      return last && ACTION_KEYS.includes(last.key) ? last.key : '';
    });
    function isAction(col: OpsColumn) {
      return !!actionKey.value && col.key === actionKey.value;
    }

    function measure() {
      const el: HTMLElement | undefined = tableRef.value?.$el;
      if (!el) return;
      let o = 0;
      el.querySelectorAll('td.ops-action-col .cell').forEach((cell) => {
        const children = Array.from(cell.children) as HTMLElement[];
        if (!children.length) return;
        const first = children[0].getBoundingClientRect();
        const right = children[children.length - 1].getBoundingClientRect().right - first.left;
        const sw = Math.max(...children.map((c) => c.scrollWidth));
        o = Math.max(o, right, sw);
      });
      if (o <= 0) return;
      const c = Math.max(ACTION_MIN, Math.ceil(o + ACTION_PADDING * 2 + 2));
      if (actionWidth.value === undefined || Math.abs(actionWidth.value - c) >= 1) {
        actionWidth.value = c;
        relayout();
      }
    }
    function relayout() {
      nextTick(() => tableRef.value?.doLayout?.());
    }

    let ro: ResizeObserver | null = null;
    onMounted(() => {
      nextTick(measure);
      if (typeof ResizeObserver !== 'undefined' && tableRef.value?.$el) {
        ro = new ResizeObserver(() => {
          tableRef.value?.doLayout?.();
          measure();
        });
        ro.observe(tableRef.value.$el);
      }
    });
    onBeforeUnmount(() => {
      ro?.disconnect();
      ro = null;
    });
    watch(
      () => [props.rows, props.columns],
      () => nextTick(measure),
      { flush: 'post' },
    );
    // 与原型 h1 一致：列配置变化时清空拖拽宽度状态并重新布局
    watch(
      () => props.columns,
      () => {
        widthState.value = {};
        relayout();
      },
      { deep: true },
    );
    watch(
      () => props.rows.length,
      () => nextTick(measure),
      { flush: 'post' },
    );

    function keyOf(row: any, index: number) {
      if (typeof props.rowKey === 'function') return props.rowKey(row, index);
      return row[props.rowKey] ?? index;
    }
    function rowClassOf(data: { row: any; rowIndex: number }) {
      return typeof props.rowClassName === 'function' ? props.rowClassName(data.row, data.rowIndex) : props.rowClassName;
    }
    function cellValue(column: OpsColumn, row: any, index: number) {
      if (column.formatter) return column.formatter(row, index);
      const v = row[column.prop || column.key];
      return v == null || v === '' ? '—' : v;
    }
    function onHeaderDragEnd(newWidth: number, _oldWidth: number, column: any) {
      const key = column?.property || column?.prop || column?.columnKey || column?.rawColumnKey;
      if (!key || ACTION_KEYS.includes(key) || INDEX_KEYS.includes(key) || column.type === 'selection') return;
      if (column.fixed === 'right' || column.fixed === true) return;
      const n = Number(newWidth);
      if (!Number.isFinite(n) || n <= 0) return;
      widthState.value = { ...widthState.value, [key]: n };
      relayout();
    }

    function renderColumn(col: OpsColumn): VNode {
      const isAct = isAction(col);
      const columnProps: Record<string, any> = {
        prop: col.prop,
        label: col.label,
        width: isAct ? (actionWidth.value ?? fallbackActionWidth(col.width, col.minWidth)) : col.width,
        'min-width': isAct ? undefined : col.minWidth,
        align: 'center',
        'header-align': 'center',
        fixed: isAct ? 'right' : col.fixed,
        'label-class-name': isAct ? 'ops-action-col' : col.headerClassName,
        'class-name': isAct ? 'ops-action-col' : col.className,
        'header-style': col.style,
        'show-overflow-tooltip': col.showOverflowTooltip,
      };

      const cellSlot = slots[`cell-${col.key}`];
      const genericCell = slots.cell;
      const headerSlot = slots[`header-${col.key}`];
      const genericHeader = slots.header;

      return h(
        ElTableColumn,
        { key: col.key, ...columnProps },
        {
          header: () =>
            headerSlot
              ? headerSlot({ cell: { key: col.key, label: col.label } })
              : genericHeader
                ? genericHeader({ cell: { key: col.key, label: col.label }, index: 0 })
                : [col.label],
          default: (scope: { row: any; $index: number; column?: any }) => {
            const row = scope?.row ?? {};
            const index = scope?.$index ?? -1;
            const column = col.column || {};
            if (cellSlot) return cellSlot({ row, column, index });
            if (genericCell) return genericCell({ row, column, index });
            return [col.column ? cellValue(col.column as OpsColumn, row, index) : '—'];
          },
        },
      );
    }

    return () => {
      const children: VNode[] = [];
      if (props.selectable) {
        children.push(
          h(ElTableColumn, { key: 'selection', type: 'selection', width: '38', align: 'center', 'header-align': 'center' }),
        );
      }
      processed.value.forEach((col) => children.push(renderColumn(col)));

      return h(
        ElTable as any,
        {
          ...attrs,
          ref: tableRef,
          class: ['ops-data-table', { 'ops-data-table--clickable': props.clickableRows }],
          data: props.rows,
          border: '',
          fit: '',
          'tooltip-options': { appendTo: 'body', placement: 'top' },
          'row-key': (row: any, index: number) => String(keyOf(row, index)),
          'row-class-name': rowClassOf,
          onHeaderDragend: (w: number, ow: number, c: any) => onHeaderDragEnd(w, ow, c),
          onRowClick: (row: any) => emit('row-click', row, props.rows.indexOf(row)),
          onSelectionChange: (rows: any[]) => emit('selection-change', rows),
        },
        {
          empty: () =>
            slots.empty ? slots.empty() : [h('div', { class: props.emptyClassName }, props.emptyText)],
          default: () => children,
        },
      );
    };
  },
});
</script>