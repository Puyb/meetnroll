import vueI18n from '@intlify/eslint-plugin-vue-i18n'
import skipFormatting from '@vue/eslint-config-prettier/skip-formatting'
import { defineConfigWithVueTs, vueTsConfigs } from '@vue/eslint-config-typescript'
import pluginVue from 'eslint-plugin-vue'

export default defineConfigWithVueTs(
  { ignores: ['dist/**', 'node_modules/**', 'src/api/schema.d.ts'] },
  pluginVue.configs['flat/recommended'],
  vueTsConfigs.recommended,
  ...vueI18n.configs.recommended,
  {
    settings: {
      'vue-i18n': {
        localeDir: './src/i18n/*.json',
        messageSyntaxVersion: '^11.0.0',
      },
    },
    rules: {
      // Aucune chaine d'interface en dur : tout passe par vue-i18n (fiche 0.4).
      '@intlify/vue-i18n/no-raw-text': [
        'error',
        { ignoreText: ['Meet and Roll'], ignorePattern: '^[-·•|/—:.,()]+$' },
      ],
      '@intlify/vue-i18n/no-unused-keys': ['error', { extensions: ['.ts', '.vue'] }],
      '@intlify/vue-i18n/no-missing-keys': 'error',
    },
  },
  {
    files: ['tests/**'],
    rules: { '@intlify/vue-i18n/no-raw-text': 'off' },
  },
  skipFormatting,
)
