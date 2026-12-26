<script setup>
// 表单字段外壳：关联的 label、控件插槽、字段下方的校验提示或帮助文字。
// 插槽提供 control（id 与 aria 属性），绑定到控件上即可完成无障碍关联：
//   <FormField label="用户名" required :error="errors.username">
//     <template #default="{ control }"><input v-bind="control" v-model="form.username" class="input" /></template>
//   </FormField>
import { computed, useId } from 'vue'

const props = defineProps({
  label: { type: String, required: true },
  required: { type: Boolean, default: false },
  error: { type: String, default: '' },
  hint: { type: String, default: '' },
})

const id = useId()

const control = computed(() => {
  const described = []
  if (props.error) described.push(`${id}-error`)
  else if (props.hint) described.push(`${id}-hint`)
  return {
    id,
    'aria-describedby': described.length ? described.join(' ') : undefined,
    'aria-invalid': props.error ? 'true' : undefined,
  }
})
</script>

<template>
  <div class="field">
    <label :for="id" :class="{ req: required }">{{ label }}</label>
    <slot :control="control" />
    <p v-if="error" :id="`${id}-error`" class="field-error">{{ error }}</p>
    <p v-else-if="hint" :id="`${id}-hint`" class="field-hint">{{ hint }}</p>
  </div>
</template>
