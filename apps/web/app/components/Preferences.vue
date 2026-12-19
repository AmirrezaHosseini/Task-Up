<script setup lang="ts">
import { Sun, Moon, Languages } from 'lucide-vue-next'
import { language, dark, tr } from '../lib/preferences'
</script>
<template>
  <div class="preferences">
    <label class="locale-picker">
      <Languages aria-hidden="true"/>
      <span>{{language==='en'?'EN':'فا'}}</span>
      <select v-model="language" :aria-label="tr('Language')" :title="tr('Language')">
        <option value="en" lang="en">English</option>
        <option value="fa" lang="fa">فارسی</option>
      </select>
    </label>
    <button type="button" class="theme-switch" :aria-pressed="dark"
      :aria-label="dark?tr('Switch to light mode'):tr('Switch to dark mode')"
      :title="dark?tr('Switch to light mode'):tr('Switch to dark mode')" @click="dark=!dark">
      <Sun v-if="dark"/><Moon v-else/>
    </button>
  </div>
</template>
