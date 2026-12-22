import { toCanvas } from 'html-to-image'

const PAGE_CSS_HEIGHT = 1120
const EXPORT_WIDTH = 800
const PIXEL_RATIO = 2

function esc(value) {
  return String(value == null ? '' : value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

function formatTime(value) {
  if (!value) return ''
  try {
    const d = value instanceof Date ? value : new Date(value)
    if (Number.isNaN(d.getTime())) return String(value)
    const pad = (n) => String(n).padStart(2, '0')
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
  } catch {
    return String(value)
  }
}

function buildNode(snapshot, meta) {
  const root = document.createElement('div')
  root.style.cssText = [
    `width:${EXPORT_WIDTH}px`,
    'box-sizing:border-box',
    'padding:32px 36px 40px',
    'background:#ffffff',
    'color:#1f2937',
    'font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif',
    'font-size:15px',
    'line-height:1.7',
    'position:fixed',
    'left:-99999px',
    'top:0',
    'z-index:-1',
  ].join(';')

  const blocks = snapshot?.blocks || []
  const parts = []
  parts.push(`
    <div style="border-bottom:2px solid #2563eb;padding-bottom:14px;margin-bottom:20px;">
      <div style="font-size:22px;font-weight:700;color:#111827;word-break:break-word;">${esc(snapshot?.source_title || 'AI 对话分享')}</div>
      <div style="margin-top:8px;font-size:12px;color:#6b7280;">
        分享人：${esc(snapshot?.sharer?.display_name || meta.sharerName || '未知')}
        &nbsp;·&nbsp; 分享时间：${esc(formatTime(snapshot?.created_at || new Date()))}
        &nbsp;·&nbsp; 共 ${blocks.length} 段内容
        ${meta.redacted ? '&nbsp;·&nbsp; 已自动脱敏' : '&nbsp;·&nbsp; 未脱敏'}
      </div>
    </div>
  `)

  blocks.forEach((block, index) => {
    const isUser = block.role === 'user'
    const roleLabel = isUser ? '用户' : 'AI 助手'
    const roleColor = isUser ? '#2563eb' : '#059669'
    const bg = isUser ? '#f8fafc' : '#ffffff'
    const border = isUser ? '#e2e8f0' : '#e5e7eb'
    const content = esc(block.content || '')
    let attachHtml = ''
    if (Array.isArray(block.attachments) && block.attachments.length) {
      const rows = block.attachments.map((att) => {
        const name = esc(att.name || att.filename || '附件')
        const extra = att.type === 'table' || att.rows
          ? `${att.rows || 0} 行${att.columns && att.columns.length ? ' · ' + esc(att.columns.join(' / ')) : ''}`
          : (att.size ? `${Math.round(att.size / 1024)} KB` : '')
        return `<div style="margin-top:6px;padding:6px 10px;background:#f1f5f9;border-radius:6px;font-size:12px;color:#475569;">📎 ${name}${extra ? '（' + extra + '）' : ''}</div>`
      }).join('')
      attachHtml = `<div style="margin-top:8px;">${rows}</div>`
    }
    parts.push(`
      <div style="margin-bottom:16px;padding:14px 16px;background:${bg};border:1px solid ${border};border-radius:10px;page-break-inside:avoid;">
        <div style="display:flex;justify-content:space-between;font-size:12px;color:#6b7280;margin-bottom:8px;">
          <span style="color:${roleColor};font-weight:600;">${roleLabel} · #${index + 1}</span>
          <span>${esc(formatTime(block.created_at))}</span>
        </div>
        <div style="white-space:pre-wrap;word-break:break-word;font-size:14px;line-height:1.75;color:#1f2937;">${content}</div>
        ${attachHtml}
      </div>
    `)
  })

  parts.push(`
    <div style="margin-top:22px;padding-top:12px;border-top:1px solid #e5e7eb;font-size:11px;color:#9ca3af;text-align:center;">
      内部资料，请勿外传 · 溯源码：${esc(meta.traceCode || '')}
    </div>
  `)
  root.innerHTML = parts.join('')
  return root
}

function drawWatermark(ctx, width, height, ratio, meta) {
  ctx.save()
  ctx.font = `600 ${16 * ratio}px "Microsoft YaHei", sans-serif`
  ctx.fillStyle = 'rgba(15, 23, 42, 0.075)'
  ctx.rotate(-Math.PI / 7)
  const text = `${meta.watermarkText || '内部资料'}${meta.traceCode ? ' · ' + meta.traceCode : ''}`
  const stepX = 360 * ratio
  const stepY = 150 * ratio
  for (let y = -height; y < height * 1.5; y += stepY) {
    for (let x = -width; x < width * 1.5; x += stepX) {
      ctx.fillText(text, x, y)
    }
  }
  ctx.restore()
}

export async function renderShareToImages(snapshot, options = {}) {
  const meta = {
    sharerName: options.sharerName || '',
    traceCode: options.traceCode || '',
    redacted: options.redacted !== false,
    watermarkText: options.watermarkText || `内部资料 · ${options.sharerName || ''} · ${formatTime(new Date())}`,
  }
  const node = buildNode(snapshot, meta)
  document.body.appendChild(node)
  let bigCanvas
  try {
    bigCanvas = await toCanvas(node, {
      backgroundColor: '#ffffff',
      pixelRatio: PIXEL_RATIO,
      cacheBust: true,
      width: EXPORT_WIDTH,
      style: { transform: 'none', position: 'static' },
    })
  } finally {
    if (node.parentNode) node.parentNode.removeChild(node)
  }

  const ratio = PIXEL_RATIO
  const pagePx = Math.round(PAGE_CSS_HEIGHT * ratio)
  const totalPages = Math.max(1, Math.ceil(bigCanvas.height / pagePx))
  const pages = []
  for (let i = 0; i < totalPages; i += 1) {
    const sliceHeight = Math.min(pagePx, bigCanvas.height - i * pagePx)
    const pageCanvas = document.createElement('canvas')
    pageCanvas.width = bigCanvas.width
    pageCanvas.height = sliceHeight
    const ctx = pageCanvas.getContext('2d')
    ctx.fillStyle = '#ffffff'
    ctx.fillRect(0, 0, pageCanvas.width, pageCanvas.height)
    ctx.drawImage(
      bigCanvas,
      0, i * pagePx, bigCanvas.width, sliceHeight,
      0, 0, bigCanvas.width, sliceHeight
    )
    drawWatermark(ctx, pageCanvas.width, pageCanvas.height, ratio, meta)
    // 页码水印
    ctx.save()
    ctx.font = `${12 * ratio}px "Microsoft YaHei", sans-serif`
    ctx.fillStyle = 'rgba(71, 85, 105, 0.85)'
    ctx.textAlign = 'right'
    const pageText = `${meta.traceCode ? meta.traceCode + ' · ' : ''}第 ${i + 1} / ${totalPages} 页`
    ctx.fillText(pageText, pageCanvas.width - 24 * ratio, pageCanvas.height - 16 * ratio)
    ctx.restore()
    pages.push(pageCanvas.toDataURL('image/png'))
  }
  return { pages, totalPages, traceCode: meta.traceCode }
}

export function dataUrlToBlob(dataUrl) {
  const parts = dataUrl.split(',')
  const mime = parts[0].match(/:(.*?);/)?.[1] || 'image/png'
  const binary = atob(parts[1])
  const len = binary.length
  const bytes = new Uint8Array(len)
  for (let i = 0; i < len; i += 1) bytes[i] = binary.charCodeAt(i)
  return new Blob([bytes], { type: mime })
}

export async function copyImageToClipboard(dataUrl) {
  if (!navigator.clipboard || typeof window.ClipboardItem === 'undefined') {
    return false
  }
  if (window.isSecureContext === false) {
    return false
  }
  try {
    const blob = dataUrlToBlob(dataUrl)
    await navigator.clipboard.write([new window.ClipboardItem({ 'image/png': blob })])
    return true
  } catch {
    return false
  }
}

export function downloadDataUrl(dataUrl, filename) {
  const link = document.createElement('a')
  link.href = dataUrl
  link.download = filename || 'share.png'
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
}

export function formatShareTime(value) {
  return formatTime(value)
}
