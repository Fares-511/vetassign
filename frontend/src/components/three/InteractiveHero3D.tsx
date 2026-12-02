import { useEffect, useRef, useState } from 'react'
import { Loader2, MousePointerClick } from 'lucide-react'
import * as THREE from 'three'
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js'
// CUSTOMIZE: To load a custom .glb/.gltf 3D model, uncomment GLTFLoader below:
// import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import type { DepartmentId } from '../../types/assignment'

// CUSTOMIZE: Swap department material colors & metallic accents here
const DEPT_STYLES: Record<
  DepartmentId,
  { primary: string; emissive: string; accent: string; labelEn: string; labelAr: string }
> = {
  meat_hygiene: {
    primary: '#0F766E',
    emissive: '#0D9488',
    accent: '#2DD4BF',
    labelEn: 'Clinical Bio-Lattice',
    labelAr: 'نموذج الفحص الصحي',
  },
  theriogenology: {
    primary: '#0D9488',
    emissive: '#0F766E',
    accent: '#38BDF8',
    labelEn: '3D DNA Double Helix',
    labelAr: 'نموذج الحمض النووي ثلاثي الأبعاد',
  },
  infectious_diseases: {
    primary: '#0F766E',
    emissive: '#0369A1',
    accent: '#34D399',
    labelEn: '3D Viral Capsid Model',
    labelAr: 'نموذج الغلاف الفيروسي',
  },
  pathology_parasitology: {
    primary: '#115E59',
    emissive: '#0F766E',
    accent: '#5EEAD4',
    labelEn: '3D Cellular Specimen',
    labelAr: 'نموذج الخلية المجهري',
  },
}

interface InteractiveHero3DProps {
  department: DepartmentId
  darkMode: boolean
  enabled: boolean
  isArabic: boolean
  hintText: string
}

interface BurstParticle {
  mesh: THREE.Mesh
  vel: THREE.Vector3
  life: number
  maxLife: number
}

function createHeroSpecimen(
  department: DepartmentId,
  coreMat: THREE.MeshPhysicalMaterial,
  metalMat: THREE.MeshStandardMaterial,
  wireMat: THREE.MeshBasicMaterial,
  isMobile: boolean,
): THREE.Group {
  const root = new THREE.Group()

  if (department === 'theriogenology') {
    const segs = isMobile ? 32 : 64
    const ptsA: THREE.Vector3[] = []
    const ptsB: THREE.Vector3[] = []
    for (let i = 0; i <= segs; i++) {
      const t = i / segs
      const angle = t * Math.PI * 3.4
      const y = (t - 0.5) * 3.0
      ptsA.push(new THREE.Vector3(Math.cos(angle) * 0.65, y, Math.sin(angle) * 0.65))
      ptsB.push(new THREE.Vector3(Math.cos(angle + Math.PI) * 0.65, y, Math.sin(angle + Math.PI) * 0.65))
    }
    root.add(
      new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(ptsA), segs, 0.075, 10, false), coreMat),
      new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(ptsB), segs, 0.075, 10, false), coreMat),
    )
    const rungGeo = new THREE.CylinderGeometry(0.032, 0.032, 1.3, 8)
    const nodeGeo = new THREE.SphereGeometry(0.105, 12, 12)
    for (let i = 1; i < 11; i++) {
      const t = i / 11
      const angle = t * Math.PI * 3.4
      const y = (t - 0.5) * 3.0
      const rung = new THREE.Mesh(rungGeo, metalMat)
      rung.position.set(0, y, 0)
      rung.rotation.z = Math.PI / 2
      rung.rotation.y = -angle
      const n1 = new THREE.Mesh(nodeGeo, metalMat)
      n1.position.set(Math.cos(angle) * 0.65, y, Math.sin(angle) * 0.65)
      const n2 = new THREE.Mesh(nodeGeo, metalMat)
      n2.position.set(Math.cos(angle + Math.PI) * 0.65, y, Math.sin(angle + Math.PI) * 0.65)
      root.add(rung, n1, n2)
    }
    root.rotation.z = 0.25
    return root
  }

  if (department === 'infectious_diseases' || department === 'pathology_parasitology') {
    const core = new THREE.Mesh(new THREE.IcosahedronGeometry(1.05, isMobile ? 1 : 2), coreMat)
    const cage = new THREE.Mesh(new THREE.IcosahedronGeometry(1.22, 1), wireMat)
    root.add(core, cage)

    const refGeo = new THREE.IcosahedronGeometry(1.08, 0)
    const pos = refGeo.attributes.position
    const seen = new Set<string>()
    const stemGeo = new THREE.CylinderGeometry(0.03, 0.055, 0.34, 8)
    const tipGeo = new THREE.SphereGeometry(0.11, 10, 10)
    const up = new THREE.Vector3(0, 1, 0)

    for (let i = 0; i < pos.count; i++) {
      const v = new THREE.Vector3().fromBufferAttribute(pos, i)
      const key = `${v.x.toFixed(2)},${v.y.toFixed(2)},${v.z.toFixed(2)}`
      if (seen.has(key)) continue
      seen.add(key)
      const dir = v.clone().normalize()
      const spike = new THREE.Group()
      const stem = new THREE.Mesh(stemGeo, metalMat)
      stem.position.y = 0.17
      const tip = new THREE.Mesh(tipGeo, metalMat)
      tip.position.y = 0.36
      spike.add(stem, tip)
      spike.position.copy(dir.clone().multiplyScalar(1.05))
      spike.quaternion.setFromUnitVectors(up, dir)
      root.add(spike)
    }
    refGeo.dispose()

    const halo = new THREE.Mesh(new THREE.TorusGeometry(1.62, 0.025, 10, isMobile ? 40 : 72), metalMat)
    halo.rotation.x = Math.PI / 2.5
    root.add(halo)
    return root
  }

  // Default: Meat Hygiene — Iridescent Clinical Bio-Shield TorusKnot + Halo
  const knot = new THREE.Mesh(
    new THREE.TorusKnotGeometry(0.92, 0.27, isMobile ? 80 : 144, isMobile ? 16 : 26, 2, 3),
    coreMat,
  )
  const prism = new THREE.Mesh(new THREE.OctahedronGeometry(1.68, 0), wireMat)
  const ring = new THREE.Mesh(new THREE.TorusGeometry(1.52, 0.026, 12, isMobile ? 40 : 72), metalMat)
  ring.rotation.x = Math.PI / 3
  root.add(knot, prism, ring)
  return root
}

export function InteractiveHero3D({
  department,
  darkMode,
  enabled,
  isArabic,
  hintText,
}: InteractiveHero3DProps) {
  const mountRef = useRef<HTMLDivElement | null>(null)
  const [loading, setLoading] = useState(true)
  const [webglError, setWebglError] = useState(false)
  const [hovered, setHovered] = useState(false)
  const [pulseCount, setPulseCount] = useState(0)

  const styleMeta = DEPT_STYLES[department]

  useEffect(() => {
    if (!enabled || !mountRef.current) return
    const container = mountRef.current
    const isMobile = window.innerWidth < 768
    setLoading(true)
    setWebglError(false)

    let renderer: THREE.WebGLRenderer
    try {
      renderer = new THREE.WebGLRenderer({
        antialias: true,
        alpha: true,
        powerPreference: 'high-performance',
      })
    } catch {
      setWebglError(true)
      setLoading(false)
      return
    }

    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2))
    renderer.setSize(container.clientWidth, container.clientHeight)
    renderer.setClearColor(0x000000, 0)
    renderer.toneMapping = THREE.ACESFilmicToneMapping
    renderer.toneMappingExposure = darkMode ? 1.2 : 1.08
    container.innerHTML = ''
    container.appendChild(renderer.domElement)

    const scene = new THREE.Scene()
    const pmrem = new THREE.PMREMGenerator(renderer)
    const envTex = pmrem.fromScene(new RoomEnvironment(), 0.04)
    scene.environment = envTex.texture

    const camera = new THREE.PerspectiveCamera(
      isMobile ? 46 : 38,
      Math.max(container.clientWidth, 1) / Math.max(container.clientHeight, 1),
      0.1,
      50,
    )
    const baseCamZ = isMobile ? 5.6 : 4.8
    camera.position.set(0, 0.15, baseCamZ)

    // Studio three-point lighting (ambient + directional key + cyan rim)
    const ambient = new THREE.AmbientLight(0xffffff, darkMode ? 0.55 : 0.9)
    const keyLight = new THREE.DirectionalLight(0xffffff, darkMode ? 1.8 : 1.5)
    keyLight.position.set(4, 5, 6)
    const rimLight = new THREE.PointLight(new THREE.Color(styleMeta.accent), 2.8, 16)
    rimLight.position.set(-4, -2, 3.5)
    scene.add(ambient, keyLight, rimLight)

    // Modern iridescent frosted-glass PBR material
    const coreMat = new THREE.MeshPhysicalMaterial({
      color: new THREE.Color(styleMeta.primary),
      emissive: new THREE.Color(styleMeta.emissive),
      emissiveIntensity: darkMode ? 0.22 : 0.12,
      roughness: 0.14,
      metalness: 0.22,
      clearcoat: 1.0,
      clearcoatRoughness: 0.08,
      iridescence: 0.9,
      iridescenceIOR: 1.42,
    })
    const metalMat = new THREE.MeshStandardMaterial({
      color: new THREE.Color(styleMeta.accent),
      roughness: 0.2,
      metalness: 0.72,
    })
    const wireMat = new THREE.MeshBasicMaterial({
      color: new THREE.Color(styleMeta.accent),
      wireframe: true,
      transparent: true,
      opacity: darkMode ? 0.28 : 0.2,
    })

    const specimenGroup = createHeroSpecimen(department, coreMat, metalMat, wireMat, isMobile)
    scene.add(specimenGroup)

    /*
     * CUSTOMIZE: Replace `createHeroSpecimen(...)` with your own .glb/.gltf model:
     * const loader = new GLTFLoader()
     * loader.load('/models/your-specimen.glb', (gltf) => {
     *   gltf.scene.scale.setScalar(1.2)
     *   scene.add(gltf.scene)
     * })
     */

    // Particle burst pool triggered on click
    const burstGroup = new THREE.Group()
    scene.add(burstGroup)
    const burstGeo = new THREE.SphereGeometry(0.055, 8, 8)
    const burstMat = new THREE.MeshBasicMaterial({
      color: new THREE.Color(styleMeta.accent),
      transparent: true,
      opacity: 0.95,
    })
    const activeBursts: BurstParticle[] = []

    const spawnBurst = (origin: THREE.Vector3) => {
      const count = isMobile ? 16 : 30
      for (let i = 0; i < count; i++) {
        const m = new THREE.Mesh(burstGeo, burstMat.clone())
        m.position.copy(origin)
        const theta = Math.random() * Math.PI * 2
        const phi = Math.acos(2 * Math.random() - 1)
        const speed = 1.6 + Math.random() * 2.4
        const vel = new THREE.Vector3(
          Math.sin(phi) * Math.cos(theta) * speed,
          Math.sin(phi) * Math.sin(theta) * speed,
          Math.cos(phi) * speed,
        )
        burstGroup.add(m)
        activeBursts.push({ mesh: m, vel, life: 0, maxLife: 0.65 + Math.random() * 0.35 })
      }
    }

    // Raycasting for hover highlights, click bursts, and drag-to-orbit
    const raycaster = new THREE.Raycaster()
    const ndc = new THREE.Vector2(-10, -10)
    const domEl = renderer.domElement
    let isHovered = false
    let isDragging = false
    let dragDistance = 0
    let prevX = 0
    let prevY = 0
    let spinVelocityY = 0
    let focusZoomPulse = 0
    const targetRot = { x: 0.14, y: 0.4 }

    const updateNdc = (clientX: number, clientY: number) => {
      const rect = domEl.getBoundingClientRect()
      if (rect.width === 0 || rect.height === 0) return
      ndc.x = ((clientX - rect.left) / rect.width) * 2 - 1
      ndc.y = -((clientY - rect.top) / rect.height) * 2 + 1
    }

    const onPointerDown = (e: PointerEvent) => {
      isDragging = true
      dragDistance = 0
      prevX = e.clientX
      prevY = e.clientY
      updateNdc(e.clientX, e.clientY)
      domEl.setPointerCapture(e.pointerId)
    }

    const onPointerMove = (e: PointerEvent) => {
      updateNdc(e.clientX, e.clientY)
      if (isDragging) {
        const dx = e.clientX - prevX
        const dy = e.clientY - prevY
        dragDistance += Math.abs(dx) + Math.abs(dy)
        prevX = e.clientX
        prevY = e.clientY
        targetRot.y += dx * 0.014
        targetRot.x = Math.max(-0.9, Math.min(0.9, targetRot.x + dy * 0.01))
        return
      }
      raycaster.setFromCamera(ndc, camera)
      const hits = raycaster.intersectObjects(specimenGroup.children, true)
      const nextHover = hits.length > 0
      if (nextHover !== isHovered) {
        isHovered = nextHover
        setHovered(nextHover)
      }
    }

    const onPointerUp = (e: PointerEvent) => {
      if (isDragging && dragDistance < 8) {
        // Click interaction: trigger burst + spin impulse + focus zoom pulse
        raycaster.setFromCamera(ndc, camera)
        const hits = raycaster.intersectObjects(specimenGroup.children, true)
        const origin = hits[0]?.point ?? new THREE.Vector3(0, 0, 0)
        spawnBurst(origin)
        spinVelocityY += 0.24
        focusZoomPulse = 0.55
        setPulseCount((c) => c + 1)
      }
      isDragging = false
      if (domEl.hasPointerCapture(e.pointerId)) {
        domEl.releasePointerCapture(e.pointerId)
      }
    }

    const onPointerLeave = () => {
      isHovered = false
      setHovered(false)
    }

    // Scroll-driven camera pull-back inside the hero
    let scrollFactor = 0
    const onScroll = () => {
      scrollFactor = Math.max(0, Math.min(1, window.scrollY / 520))
    }
    window.addEventListener('scroll', onScroll, { passive: true })

    domEl.addEventListener('pointerdown', onPointerDown)
    domEl.addEventListener('pointermove', onPointerMove)
    domEl.addEventListener('pointerup', onPointerUp)
    domEl.addEventListener('pointercancel', onPointerUp)
    domEl.addEventListener('pointerleave', onPointerLeave)

    const onResize = () => {
      const w = Math.max(container.clientWidth, 1)
      const h = Math.max(container.clientHeight, 1)
      camera.fov = window.innerWidth < 768 ? 46 : 38
      camera.aspect = w / h
      camera.updateProjectionMatrix()
      renderer.setSize(w, h)
    }
    window.addEventListener('resize', onResize)

    let paused = document.hidden
    const onVisibility = () => {
      paused = document.hidden
    }
    document.addEventListener('visibilitychange', onVisibility)

    let rafId = 0
    let firstFrameDone = false
    const clock = new THREE.Clock()

    const animate = () => {
      rafId = requestAnimationFrame(animate)
      if (paused) return

      const dt = Math.min(clock.getDelta(), 0.05)
      const elapsed = clock.elapsedTime

      // Idle float + hover highlight + click spin impulse
      specimenGroup.position.y = Math.sin(elapsed * 1.6) * 0.09
      const targetScale = isHovered ? 1.07 : 1.0
      specimenGroup.scale.lerp(new THREE.Vector3(targetScale, targetScale, targetScale), 0.1)

      const targetEmissive = isHovered ? (darkMode ? 0.52 : 0.32) : darkMode ? 0.22 : 0.12
      coreMat.emissiveIntensity += (targetEmissive - coreMat.emissiveIntensity) * 0.1

      if (!isDragging) {
        targetRot.y += dt * 0.45 + spinVelocityY
      }
      spinVelocityY *= 0.92
      focusZoomPulse *= 0.91

      specimenGroup.rotation.y += (targetRot.y - specimenGroup.rotation.y) * 0.12
      specimenGroup.rotation.x += (targetRot.x - specimenGroup.rotation.x) * 0.12

      // Update click burst particles
      for (let i = activeBursts.length - 1; i >= 0; i--) {
        const bp = activeBursts[i]
        bp.life += dt
        bp.mesh.position.addScaledVector(bp.vel, dt)
        bp.vel.multiplyScalar(0.95)
        const ratio = Math.max(0, 1 - bp.life / bp.maxLife)
        bp.mesh.scale.setScalar(ratio)
        ;(bp.mesh.material as THREE.MeshBasicMaterial).opacity = ratio
        if (bp.life >= bp.maxLife) {
          burstGroup.remove(bp.mesh)
          ;(bp.mesh.material as THREE.Material).dispose()
          activeBursts.splice(i, 1)
        }
      }

      // Scroll-driven camera zoom & subtle mouse parallax
      const desiredZ = baseCamZ + scrollFactor * 1.15 - focusZoomPulse
      camera.position.z += (desiredZ - camera.position.z) * 0.1
      camera.position.y += (0.15 + scrollFactor * 0.45 - camera.position.y) * 0.08
      camera.lookAt(0, 0, 0)

      renderer.render(scene, camera)
      if (!firstFrameDone) {
        firstFrameDone = true
        setLoading(false)
      }
    }

    animate()

    return () => {
      cancelAnimationFrame(rafId)
      domEl.removeEventListener('pointerdown', onPointerDown)
      domEl.removeEventListener('pointermove', onPointerMove)
      domEl.removeEventListener('pointerup', onPointerUp)
      domEl.removeEventListener('pointercancel', onPointerUp)
      domEl.removeEventListener('pointerleave', onPointerLeave)
      window.removeEventListener('scroll', onScroll)
      window.removeEventListener('resize', onResize)
      document.removeEventListener('visibilitychange', onVisibility)

      activeBursts.forEach((bp) => {
        ;(bp.mesh.material as THREE.Material).dispose()
      })
      specimenGroup.traverse((obj) => {
        if (obj instanceof THREE.Mesh) obj.geometry.dispose()
      })
      burstGeo.dispose()
      burstMat.dispose()
      coreMat.dispose()
      metalMat.dispose()
      wireMat.dispose()
      envTex.dispose()
      pmrem.dispose()
      renderer.dispose()
      if (domEl.parentNode === container) {
        container.removeChild(domEl)
      }
    }
  }, [department, darkMode, enabled])

  if (!enabled) return null

  return (
    <div className="relative flex h-full min-h-[245px] flex-col justify-between overflow-hidden rounded-2xl border border-teal-200/70 bg-gradient-to-br from-teal-50/80 via-white/75 to-sky-50/70 p-3.5 shadow-inner dark:border-slate-700/80 dark:from-slate-900/90 dark:via-slate-950/80 dark:to-teal-950/50">
      <div className="pointer-events-none relative z-10 flex items-center justify-between gap-2">
        <span className="rounded-full bg-white/90 px-2.5 py-1 text-[11px] font-bold text-[#0F766E] shadow-xs ring-1 ring-teal-200/80 dark:bg-slate-900/90 dark:text-teal-300 dark:ring-teal-800">
          {isArabic ? styleMeta.labelAr : styleMeta.labelEn}
        </span>
        {pulseCount > 0 && (
          <span
            key={pulseCount}
            className="animate-scale-in rounded-full bg-teal-600/15 px-2 py-0.5 text-[10px] font-semibold text-[#0F766E] dark:text-teal-300"
          >
            360°
          </span>
        )}
      </div>

      {/* Loading State while WebGL initializes */}
      {loading && !webglError && (
        <div className="pointer-events-none absolute inset-0 z-20 flex flex-col items-center justify-center gap-2 bg-white/70 backdrop-blur-xs dark:bg-slate-950/70">
          <Loader2 className="h-6 w-6 animate-spin text-[#0F766E]" />
          <span className="text-[11px] font-semibold text-slate-600 dark:text-slate-300">
            Loading 3D Stage...
          </span>
        </div>
      )}

      {/* Lightweight Fallback if WebGL is unavailable */}
      {webglError ? (
        <div className="flex flex-1 items-center justify-center py-8 text-center">
          <div className="h-24 w-24 rounded-full bg-gradient-to-tr from-[#0F766E] via-teal-400 to-sky-300 opacity-80 blur-[1px] shadow-xl" />
        </div>
      ) : (
        <div
          ref={mountRef}
          className={`h-[195px] w-full touch-none sm:h-[220px] ${
            hovered ? 'cursor-pointer' : 'cursor-grab active:cursor-grabbing'
          }`}
        />
      )}

      <div className="pointer-events-none relative z-10 flex items-center justify-center gap-1.5 text-[11px] font-medium text-slate-500 dark:text-slate-400">
        <MousePointerClick className="h-3.5 w-3.5 text-[#0F766E] dark:text-teal-400" />
        <span>{hintText}</span>
      </div>
    </div>
  )
}
