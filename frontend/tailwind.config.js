/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{vue,js,ts,jsx,tsx}",
  ],
  darkMode: 'class', // 开启类名驱动的深色模式
  theme: {
    extend: {
      colors: {
        // 覆盖默认灰色，使用更具高级感的 Zinc 色系
        zinc: {
          950: '#09090b',
        },
        // 定义强调色为紫罗兰或靛蓝
        brand: {
          50: '#f5f3ff',
          100: '#ede9fe',
          200: '#ddd6fe',
          300: '#c4b5fd',
          400: '#a78bfa',
          500: '#8b5cf6', // 主色调
          600: '#7c3aed',
          700: '#6d28d9',
          800: '#5b21b6',
          900: '#4c1d95',
        }
      },
      // 增加自定义阴影
      boxShadow: {
        'glass': '0 8px 32px 0 rgba(0, 0, 0, 0.37)',
      },
    },
  },
  plugins: [
    // 如果你还没装这个，建议运行 npm install @tailwindcss/typography
    // 它能让 Markdown 渲染出来的文字（h1, p, li）自带精美样式
    require('@tailwindcss/typography'),
  ],
}