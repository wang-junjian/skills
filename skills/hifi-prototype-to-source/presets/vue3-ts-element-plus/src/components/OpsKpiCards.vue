<template>
  <div class="ops-kpi-cards" :style="{ '--ops-kpi-columns': columns || 4 }">
    <el-card
      v-for="card in cards"
      :key="card.label"
      :class="['ops-kpi-card', [`is-${card.tone}`, { 'has-spark': !!(card.spark && card.spark.length) }]]"
      shadow="never"
    >
      <div class="ops-kpi-card__ico" :style="card.iconBg ? { background: card.iconBg } : undefined">
        <AppIcon :name="card.icon" />
      </div>
      <div class="ops-kpi-card__main">
        <h3 class="ops-kpi-card__title ops-card-title">{{ card.label }}</h3>
        <div class="ops-kpi-card__line">
          <span class="ops-kpi-card__num">{{ card.value }} <small>{{ card.unit }}</small></span>
          <span v-if="card.delta" :class="['ops-kpi-card__delta', { 'is-warn': card.deltaTone === 'warn' }]">{{ card.delta }}</span>
        </div>
        <p v-if="card.foot" class="ops-kpi-card__foot">{{ card.foot }}</p>
        <div v-if="card.spark && card.spark.length" class="ops-kpi-card__spark" aria-hidden="true">
          <i v-for="(h, i) in card.spark" :key="i" :style="{ height: h * sparkScale + 'px' }"></i>
        </div>
      </div>
    </el-card>
  </div>
</template>

<script lang="ts">
export default { __scopeId: 'data-v-eb73ce02' };
</script>

<script setup lang="ts">
import AppIcon from '@/components/AppIcon.vue';

interface KpiCard {
  label: string;
  value: string;
  unit?: string;
  foot?: string;
  delta?: string;
  deltaTone?: string;
  tone?: string;
  icon?: string;
  iconBg?: string;
  spark?: number[];
}

withDefaults(defineProps<{ cards: KpiCard[]; columns?: number; sparkScale?: number }>(), {
  columns: 0,
  sparkScale: 4,
});
</script>