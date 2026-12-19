import tailwindcss from '@tailwindcss/vite'

export default defineNuxtConfig({
  ssr: false,
  compatibilityDate: '2025-11-01',
  telemetry: false,
  devtools: { enabled: false },
  app: {head: {
    htmlAttrs:{lang:'en',dir:'ltr'}, title:'Click Up | Workspace',
    script:[{innerHTML:"try{const root=document.documentElement;root.dataset.theme=localStorage.getItem('cu.theme')==='dark'?'dark':'light';if(localStorage.getItem('cu.language')==='fa'){root.lang='fa';root.dir='rtl'}}catch{}"}],
    link:[{rel:'icon',href:'/favicon.svg'}],
  }},
  css:['@fontsource-variable/vazirmatn', '~/assets/main.css'],
  vite: {plugins:[tailwindcss()]},
  nitro: {devProxy:{'/api/':{target:'http://127.0.0.1:8000/api/',changeOrigin:false}}},
})
