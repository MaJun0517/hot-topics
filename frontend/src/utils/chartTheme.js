// ECharts 颜色主题：跟随站点 html[data-theme]，浅/深两套，与 variables.css 令牌对齐
export function getChartColors() {
  const dark = document.documentElement.dataset.theme === 'dark'
  return {
    text: dark ? '#a8b1bd' : '#64748b',
    axis: dark ? 'rgba(255,255,255,0.12)' : '#e3e9f2',
    split: dark ? 'rgba(255,255,255,0.08)' : '#f1f5f9',
    blue: dark ? '#4f7cff' : '#2563eb',
    cyan: dark ? '#22b8d4' : '#06b6d4',
    amber: dark ? '#fbbf24' : '#d97706',
    purple: dark ? '#a78bfa' : '#7c3aed',
    palette: dark
      ? ['#4f7cff', '#22b8d4', '#a78bfa', '#fbbf24', '#34d399', '#f87171']
      : ['#2563eb', '#06b6d4', '#7c3aed', '#d97706', '#16a34a', '#dc2626'],
  }
}
