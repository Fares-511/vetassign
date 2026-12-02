import { useEffect, useRef, useState } from 'react'
import { Move3d, RotateCcw } from 'lucide-react'
import * as THREE from 'three'
import type { CoverPageConfig } from '../../types/assignment'

interface CoverBook3DProps {
  cover: CoverPageConfig
  title: string
  species: string[]
  logoUrl: string | null
  darkMode: boolean
  enabled: boolean
  liveLabel: string
  dragHint: string
  resetLabel: string
}

function drawWrappedText(
  ctx: CanvasRenderingContext2D,
  text: string,
  x: number,
  y: number,
  maxWidth: number,
  lineHeight: number,
  maxLines: number,
): number {
  const words = text.split(/\s+/)
  const lines: string[] = []
  let line = ''
  for (const word of words) {
    const test = line ? `${line} ${word}` : word
    if (ctx.measureText(test).width > maxWidth && line) {
      lines.push(line)
      line = word
      if (lines.length >= maxLines - 1) break
    } else {
      line = test
    }
  }
  if (line) lines.push(line)
  lines.slice(0, maxLines).forEach((ln, idx) => {
    ctx.fillText(ln, x, y + idx * lineHeight)
  })
  return y + lines.slice(0, maxLines).length * lineHeight
}

function paintCoverCanvas(
  canvas: HTMLCanvasElement,
  cover: CoverPageConfig,
  title: string,
  species: string[],
  logoImg: HTMLImageElement | null,
) {
  const w = 840
  const h = 1188
  canvas.width = w
  canvas.height = h
  const ctx = canvas.getContext('2d')
  if (!ctx) return

  // Paper base
  ctx.fillStyle = '#FFFFFF'
  ctx.fillRect(0, 0, w, h)

  // Subtle paper grain border
  ctx.strokeStyle = '#E2E8F0'
  ctx.lineWidth = 2
  ctx.strokeRect(1, 1, w - 2, h - 2)

  const uni = (cover.university_name || 'Cairo University').toUpperCase()
  const fac = cover.faculty_name || 'Faculty of Veterinary Medicine'
  const dept = cover.department_name || ''
  const paperTitle = title.trim() || 'Veterinary Academic Paper'
  const speciesLine = species.join(', ')

  const metaRows: [string, string][] = [
    ['Student Name', cover.student_name || 'Student Name'],
    ['Academic Year', cover.academic_year || '4th Year'],
    ['Program / Group', cover.section_program || 'General'],
  ]
  if (cover.supervisor_name.trim()) {
    metaRows.push(['Supervisor', cover.supervisor_name.trim()])
  }
  metaRows.push(['Submission Date', cover.submission_date || '2026'])

  const drawLogo = (cx: number, topY: number, alignLeft = false) => {
    if (!logoImg || !logoImg.complete || logoImg.naturalWidth === 0) return topY
    const maxH = 120
    const maxW = 200
    const ratio = Math.min(maxW / logoImg.naturalWidth, maxH / logoImg.naturalHeight)
    const dw = logoImg.naturalWidth * ratio
    const dh = logoImg.naturalHeight * ratio
    const dx = alignLeft ? cx : cx - dw / 2
    ctx.drawImage(logoImg, dx, topY, dw, dh)
    return topY + dh + 28
  }

  if (cover.template === 'classic_formal') {
    // Classic double border
    ctx.strokeStyle = '#0F4C5C'
    ctx.lineWidth = 6
    ctx.strokeRect(42, 42, w - 84, h - 84)
    ctx.lineWidth = 2
    ctx.strokeRect(54, 54, w - 108, h - 108)

    ctx.textAlign = 'center'
    ctx.fillStyle = '#0F4C5C'
    ctx.font = 'bold 34px "Times New Roman", Georgia, serif'
    ctx.fillText(uni, w / 2, 130, w - 140)

    ctx.fillStyle = '#0F172A'
    ctx.font = 'bold 28px "Times New Roman", Georgia, serif'
    ctx.fillText(fac, w / 2, 174, w - 140)

    if (dept) {
      ctx.fillStyle = '#475569'
      ctx.font = 'italic 22px "Times New Roman", Georgia, serif'
      ctx.fillText(dept, w / 2, 212, w - 150)
    }

    let cursorY = drawLogo(w / 2, 248)
    cursorY = Math.max(cursorY, 340)

    // Divider + subtitle
    ctx.strokeStyle = '#0F4C5C'
    ctx.lineWidth = 2
    ctx.beginPath()
    ctx.moveTo(110, cursorY)
    ctx.lineTo(w - 110, cursorY)
    ctx.stroke()

    ctx.fillStyle = '#0F766E'
    ctx.font = 'bold 20px "Times New Roman", Georgia, serif'
    ctx.fillText('VETERINARY ACADEMIC PAPER', w / 2, cursorY + 38)

    ctx.fillStyle = '#0F172A'
    ctx.font = 'bold 38px "Times New Roman", Georgia, serif'
    const afterTitle = drawWrappedText(ctx, paperTitle, w / 2, cursorY + 105, w - 170, 50, 4)

    ctx.fillStyle = '#475569'
    ctx.font = 'italic 20px "Times New Roman", Georgia, serif'
    ctx.fillText(`Scope: ${speciesLine}`, w / 2, afterTitle + 22, w - 170)

    ctx.strokeStyle = '#0F4C5C'
    ctx.beginPath()
    ctx.moveTo(110, afterTitle + 54)
    ctx.lineTo(w - 110, afterTitle + 54)
    ctx.stroke()

    // Metadata block
    let my = Math.max(afterTitle + 115, 760)
    ctx.textAlign = 'left'
    metaRows.forEach(([k, v]) => {
      ctx.fillStyle = '#0F4C5C'
      ctx.font = 'bold 21px "Times New Roman", Georgia, serif'
      ctx.fillText(k, 120, my)
      ctx.fillStyle = '#1E293B'
      ctx.font = '21px "Times New Roman", Georgia, serif'
      ctx.fillText(v, 360, my, w - 470)
      ctx.strokeStyle = '#E2E8F0'
      ctx.lineWidth = 1.5
      ctx.beginPath()
      ctx.moveTo(120, my + 14)
      ctx.lineTo(w - 120, my + 14)
      ctx.stroke()
      my += 52
    })
  } else if (cover.template === 'modern_bordered') {
    // Deep Teal Top Banner + Left Accent Spine
    ctx.fillStyle = '#0F766E'
    ctx.fillRect(0, 0, w, 210)
    ctx.fillRect(46, 250, 10, h - 320)

    ctx.textAlign = 'left'
    ctx.fillStyle = '#FFFFFF'
    ctx.font = 'bold 32px "Times New Roman", Georgia, serif'
    ctx.fillText(uni, 62, 82, w - 120)

    ctx.fillStyle = '#CCFBF1'
    ctx.font = 'bold 24px "Times New Roman", Georgia, serif'
    ctx.fillText(fac, 62, 124, w - 120)

    if (dept) {
      ctx.fillStyle = '#E2E8F0'
      ctx.font = '20px "Times New Roman", Georgia, serif'
      ctx.fillText(dept, 62, 162, w - 120)
    }

    let cursorY = drawLogo(86, 245, true)
    cursorY = Math.max(cursorY, 320)

    ctx.fillStyle = '#0F766E'
    ctx.font = 'bold 19px "Times New Roman", Georgia, serif'
    ctx.fillText('FACULTY OF VETERINARY MEDICINE  |  ACADEMIC PAPER', 86, cursorY)

    ctx.fillStyle = '#0F766E'
    ctx.fillRect(86, cursorY + 26, 8, 175)

    ctx.fillStyle = '#0F172A'
    ctx.font = 'bold 38px "Times New Roman", Georgia, serif'
    const afterTitle = drawWrappedText(ctx, paperTitle, 118, cursorY + 72, w - 180, 50, 4)

    ctx.fillStyle = '#475569'
    ctx.font = 'italic 20px "Times New Roman", Georgia, serif'
    ctx.fillText(`Species Focus: ${speciesLine}`, 86, Math.max(afterTitle + 28, cursorY + 235), w - 150)

    // Boxed Metadata Table
    let my = 760
    metaRows.forEach(([k, v]) => {
      ctx.fillStyle = '#F0FDFA'
      ctx.fillRect(86, my - 32, 245, 52)
      ctx.strokeStyle = '#CBD5E1'
      ctx.lineWidth = 1.5
      ctx.strokeRect(86, my - 32, 245, 52)
      ctx.strokeRect(331, my - 32, w - 400, 52)

      ctx.fillStyle = '#0F4C5C'
      ctx.font = 'bold 20px "Times New Roman", Georgia, serif'
      ctx.fillText(k, 104, my)
      ctx.fillStyle = '#0F172A'
      ctx.font = '20px "Times New Roman", Georgia, serif'
      ctx.fillText(v, 350, my, w - 435)
      my += 52
    })
  } else {
    // Clean Minimal
    ctx.fillStyle = '#0F172A'
    ctx.fillRect(72, 74, w - 144, 4)
    ctx.fillRect(72, h - 78, w - 144, 2)

    ctx.textAlign = 'left'
    ctx.fillStyle = '#0F172A'
    ctx.font = 'bold 30px "Times New Roman", Georgia, serif'
    ctx.fillText(cover.university_name || 'Cairo University', 72, 130, w - 144)

    ctx.fillStyle = '#475569'
    ctx.font = '22px "Times New Roman", Georgia, serif'
    ctx.fillText(dept ? `${fac} — ${dept}` : fac, 72, 168, w - 144)

    let cursorY = drawLogo(72, 205, true)
    cursorY = Math.max(cursorY, 340)

    ctx.fillStyle = '#0F172A'
    ctx.font = 'bold 40px "Times New Roman", Georgia, serif'
    const afterTitle = drawWrappedText(ctx, paperTitle, 72, cursorY, w - 144, 52, 4)

    ctx.fillStyle = '#475569'
    ctx.font = '20px "Times New Roman", Georgia, serif'
    ctx.fillText(`Species Coverage: ${speciesLine}`, 72, afterTitle + 28, w - 144)

    ctx.strokeStyle = '#CBD5E1'
    ctx.lineWidth = 2
    ctx.beginPath()
    ctx.moveTo(72, afterTitle + 62)
    ctx.lineTo(w - 72, afterTitle + 62)
    ctx.stroke()

    let my = 780
    metaRows.forEach(([k, v]) => {
      ctx.fillStyle = '#0F4C5C'
      ctx.font = 'bold 20px "Times New Roman", Georgia, serif'
      ctx.fillText(k, 72, my)
      ctx.fillStyle = '#1E293B'
      ctx.font = '20px "Times New Roman", Georgia, serif'
      ctx.fillText(v, 330, my, w - 402)
      ctx.strokeStyle = '#E2E8F0'
      ctx.lineWidth = 1.2
      ctx.beginPath()
      ctx.moveTo(72, my + 14)
      ctx.lineTo(w - 72, my + 14)
      ctx.stroke()
      my += 50
    })
  }
}

function makePaperEdgeTexture(): THREE.CanvasTexture {
  const c = document.createElement('canvas')
  c.width = 64
  c.height = 256
  const ctx = c.getContext('2d')!
  ctx.fillStyle = '#F8FAFC'
  ctx.fillRect(0, 0, 64, 256)
  ctx.strokeStyle = '#CBD5E1'
  ctx.lineWidth = 1
  for (let x = 4; x < 64; x += 6) {
    ctx.beginPath()
    ctx.moveTo(x, 0)
    ctx.lineTo(x, 256)
    ctx.stroke()
  }
  const tex = new THREE.CanvasTexture(c)
  tex.colorSpace = THREE.SRGBColorSpace
  return tex
}

export function CoverBook3D({
  cover,
  title,
  species,
  logoUrl,
  darkMode,
  enabled,
  liveLabel,
  dragHint,
  resetLabel,
}: CoverBook3DProps) {
  const mountRef = useRef<HTMLDivElement | null>(null)
  const coverCanvasRef = useRef<HTMLCanvasElement | null>(null)
  const coverTextureRef = useRef<THREE.CanvasTexture | null>(null)
  const rotTargetRef = useRef({ x: 0.08, y: -0.34 })
  const [webglReady, setWebglReady] = useState(true)

  // Repaint dynamic cover texture whenever cover fields, title, or logo change
  useEffect(() => {
    const canvas = coverCanvasRef.current
    const texture = coverTextureRef.current
    if (!canvas || !texture) return

    if (logoUrl) {
      const img = new window.Image()
      img.crossOrigin = 'anonymous'
      img.onload = () => {
        paintCoverCanvas(canvas, cover, title, species, img)
        texture.needsUpdate = true
      }
      img.onerror = () => {
        paintCoverCanvas(canvas, cover, title, species, null)
        texture.needsUpdate = true
      }
      img.src = logoUrl
    } else {
      paintCoverCanvas(canvas, cover, title, species, null)
      texture.needsUpdate = true
    }
  }, [cover, title, species, logoUrl])

  useEffect(() => {
    if (!enabled || !mountRef.current) return
    const container = mountRef.current

    let renderer: THREE.WebGLRenderer
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true })
    } catch {
      setWebglReady(false)
      return
    }
    setWebglReady(true)

    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2))
    renderer.setSize(container.clientWidth, container.clientHeight)
    renderer.setClearColor(0x000000, 0)
    container.innerHTML = ''
    container.appendChild(renderer.domElement)

    const scene = new THREE.Scene()
    const camera = new THREE.PerspectiveCamera(
      34,
      Math.max(container.clientWidth, 1) / Math.max(container.clientHeight, 1),
      0.1,
      50,
    )
    camera.position.set(0, 0.25, 6.2)

    const ambient = new THREE.AmbientLight(0xffffff, darkMode ? 1.0 : 1.25)
    const dir = new THREE.DirectionalLight(0xffffff, 1.35)
    dir.position.set(4, 6, 7)
    const tealFill = new THREE.PointLight(0x14b8a6, 0.85, 16)
    tealFill.position.set(-4, -2, 4)
    scene.add(ambient, dir, tealFill)

    // Front cover dynamic canvas texture
    const coverCanvas = document.createElement('canvas')
    paintCoverCanvas(coverCanvas, cover, title, species, null)
    const coverTex = new THREE.CanvasTexture(coverCanvas)
    coverTex.colorSpace = THREE.SRGBColorSpace
    coverTex.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy())
    coverCanvasRef.current = coverCanvas
    coverTextureRef.current = coverTex

    if (logoUrl) {
      const img = new window.Image()
      img.crossOrigin = 'anonymous'
      img.onload = () => {
        paintCoverCanvas(coverCanvas, cover, title, species, img)
        coverTex.needsUpdate = true
      }
      img.src = logoUrl
    }

    const edgeTex = makePaperEdgeTexture()
    const edgeMat = new THREE.MeshStandardMaterial({ map: edgeTex, roughness: 0.7 })
    const spineMat = new THREE.MeshStandardMaterial({
      color: new THREE.Color('#0F766E'),
      roughness: 0.4,
      metalness: 0.1,
    })
    const backMat = new THREE.MeshStandardMaterial({
      color: new THREE.Color('#0F4C5C'),
      roughness: 0.45,
      metalness: 0.08,
    })
    const frontMat = new THREE.MeshStandardMaterial({
      map: coverTex,
      roughness: 0.35,
      metalness: 0.04,
    })

    // A4 ratio bound book stack: [right, left(spine), top, bottom, front, back]
    const bookGeo = new THREE.BoxGeometry(2.1, 2.97, 0.18)
    const bookMesh = new THREE.Mesh(bookGeo, [
      edgeMat,
      spineMat,
      edgeMat,
      edgeMat,
      frontMat,
      backMat,
    ])
    scene.add(bookMesh)

    // Soft floating floor shadow disc
    const shadowCanvas = document.createElement('canvas')
    shadowCanvas.width = 256
    shadowCanvas.height = 256
    const sCtx = shadowCanvas.getContext('2d')!
    const grad = sCtx.createRadialGradient(128, 128, 12, 128, 128, 120)
    grad.addColorStop(0, 'rgba(15, 23, 42, 0.32)')
    grad.addColorStop(1, 'rgba(15, 23, 42, 0)')
    sCtx.fillStyle = grad
    sCtx.fillRect(0, 0, 256, 256)
    const shadowTex = new THREE.CanvasTexture(shadowCanvas)
    const shadowPlane = new THREE.Mesh(
      new THREE.PlaneGeometry(3.2, 1.4),
      new THREE.MeshBasicMaterial({ map: shadowTex, transparent: true, depthWrite: false }),
    )
    shadowPlane.rotation.x = -Math.PI / 2
    shadowPlane.position.y = -1.78
    scene.add(shadowPlane)

    // Pointer drag-to-rotate controls
    let isDragging = false
    let prevX = 0
    let prevY = 0
    const domEl = renderer.domElement

    const onDown = (e: PointerEvent) => {
      isDragging = true
      prevX = e.clientX
      prevY = e.clientY
      domEl.setPointerCapture(e.pointerId)
    }
    const onMove = (e: PointerEvent) => {
      if (!isDragging) return
      const dx = e.clientX - prevX
      const dy = e.clientY - prevY
      prevX = e.clientX
      prevY = e.clientY
      rotTargetRef.current.y += dx * 0.011
      rotTargetRef.current.x = Math.max(-0.65, Math.min(0.65, rotTargetRef.current.x + dy * 0.008))
    }
    const onUp = (e: PointerEvent) => {
      isDragging = false
      if (domEl.hasPointerCapture(e.pointerId)) {
        domEl.releasePointerCapture(e.pointerId)
      }
    }

    domEl.addEventListener('pointerdown', onDown)
    domEl.addEventListener('pointermove', onMove)
    domEl.addEventListener('pointerup', onUp)
    domEl.addEventListener('pointercancel', onUp)

    const onResize = () => {
      const w = Math.max(container.clientWidth, 1)
      const h = Math.max(container.clientHeight, 1)
      camera.aspect = w / h
      camera.updateProjectionMatrix()
      renderer.setSize(w, h)
    }
    window.addEventListener('resize', onResize)

    let rafId = 0
    const clock = new THREE.Clock()

    const animate = () => {
      rafId = requestAnimationFrame(animate)
      const t = clock.getElapsedTime()

      if (!isDragging) {
        bookMesh.position.y = Math.sin(t * 1.4) * 0.06
      }

      bookMesh.rotation.y += (rotTargetRef.current.y - bookMesh.rotation.y) * 0.1
      bookMesh.rotation.x += (rotTargetRef.current.x - bookMesh.rotation.x) * 0.1

      shadowPlane.scale.setScalar(1 - bookMesh.position.y * 0.28)
      renderer.render(scene, camera)
    }
    animate()

    return () => {
      cancelAnimationFrame(rafId)
      domEl.removeEventListener('pointerdown', onDown)
      domEl.removeEventListener('pointermove', onMove)
      domEl.removeEventListener('pointerup', onUp)
      domEl.removeEventListener('pointercancel', onUp)
      window.removeEventListener('resize', onResize)

      bookGeo.dispose()
      coverTex.dispose()
      edgeTex.dispose()
      shadowTex.dispose()
      frontMat.dispose()
      backMat.dispose()
      spineMat.dispose()
      edgeMat.dispose()
      ;(shadowPlane.geometry as THREE.BufferGeometry).dispose()
      ;(shadowPlane.material as THREE.Material).dispose()
      renderer.dispose()
      coverCanvasRef.current = null
      coverTextureRef.current = null
      if (domEl.parentNode === container) {
        container.removeChild(domEl)
      }
    }
  }, [enabled, darkMode])

  if (!enabled || !webglReady) return null

  return (
    <div className="relative overflow-hidden rounded-2xl border border-teal-200/70 bg-gradient-to-br from-teal-50/70 via-white/80 to-slate-100/70 p-4 shadow-inner dark:border-slate-700/80 dark:from-slate-900/90 dark:via-slate-950/80 dark:to-teal-950/40">
      <div className="mb-2 flex items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1.5 text-xs font-bold text-[#0F766E] dark:text-teal-300">
          <Move3d className="h-4 w-4" />
          <span>{liveLabel}</span>
        </span>
        <button
          type="button"
          onClick={() => {
            rotTargetRef.current = { x: 0.08, y: -0.34 }
          }}
          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white/90 px-2.5 py-1 text-[11px] font-semibold text-slate-600 transition hover:border-teal-400 hover:text-[#0F766E] active:scale-95 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300"
        >
          <RotateCcw className="h-3 w-3" />
          <span>{resetLabel}</span>
        </button>
      </div>

      <div
        ref={mountRef}
        className="h-[310px] w-full cursor-grab touch-none active:cursor-grabbing sm:h-[340px]"
      />

      <div className="pointer-events-none mt-1 text-center text-[11px] font-medium text-slate-500 dark:text-slate-400">
        {dragHint}
      </div>
    </div>
  )
}
