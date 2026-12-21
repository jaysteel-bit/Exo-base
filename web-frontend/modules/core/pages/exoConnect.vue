<template>
  <div class="auth__wrapper">
    <div class="auth__wrapper auth__wrapper--small-centered">
      <ButtonIcon icon="iconoir-lock" />
      <p v-if="!errorKey">{{ $t('exoConnect.signingIn') }}</p>
      <template v-else>
        <p>{{ $t(errorKey) }}</p>
        <Button
          tag="nuxt-link"
          :to="{ name: 'login' }"
          type="secondary"
          size="large"
        >
          {{ $t('exoConnect.usePassword') }}
        </Button>
        <p>
          <nuxt-link :to="{ name: 'forgot-password' }">
            {{ $t('exoConnect.forgotPassword') }}
          </nuxt-link>
        </p>
      </template>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import AuthService from '@baserow/modules/core/services/auth'
import {
  exoConnectErrorKey,
  parseExoConnectHash,
  safeExoConnectNext,
} from '@baserow/modules/core/utils/exoConnect'

definePageMeta({
  layout: 'login',
})

const { $store: store, $client } = useNuxtApp()
const i18n = useI18n()
const errorKey = ref(null)

useHead({
  title: i18n.t('exoConnect.title'),
  meta: [{ name: 'referrer', content: 'no-referrer' }],
})

// The fragment only exists in the browser, so everything happens on mount.
onMounted(async () => {
  const { token, next } = parseExoConnectHash(window.location.hash)
  // Take the token out of the address bar and the history right away.
  window.history.replaceState(
    window.history.state,
    '',
    window.location.pathname
  )

  if (!token) {
    errorKey.value = 'exoConnect.missingToken'
    return
  }

  try {
    const { data } = await AuthService($client).exoConnect(token, next)
    await store.dispatch('auth/loginWithData', { data })
    // A full page load, so nothing of a previous session stays in the store.
    window.location.replace(safeExoConnectNext(data.redirect))
  } catch (error) {
    errorKey.value = exoConnectErrorKey(error)
  }
})
</script>
