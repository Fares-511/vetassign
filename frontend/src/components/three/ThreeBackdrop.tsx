import { useEffect, useRef } from 'react'
import * as THREE from 'three'
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js'
import type { DepartmentId } from '../../types/assignment'

// CUSTOMIZE: Swap light/dark palette colors and studio rim accents here
const THEME_PALETTE = {
  light: {
    primary: '#0F766E',
    accent: '#14B8A6',
    rim: '#0284C7',
    particle: '#0F766E',
    primaryOpacity: 0.24,
    wireOpacity: 0.13,
    particleOpacity: 0.28,
  },
  dark: {
    primary: '#14B8A6',
    accent: '#2DD4BF',
    rim: '#38BDF8',
    particle: '#2DD4BF',
    primaryOpacity: 0.36,
    wireOpacity: 0.22,
    particleOpacity: 0.48,
  },
} as const

// CUSTOMIZE: Adjust scroll-driven camera waypoints (scrollProgress: 0 -> 1)
const SCROLL_KEYFRAMES = {
  startPos: new THREE.Vector3(0, 0.15, 8.4),
  endPos: new THREE.Vector3(-0.65, -0.85, 6.9),
  scrollTwistY: 1.65,
  scrollTiltX: 0.32,
}

interface ThreeBackdropProps {
  department: DepartmentId
  step: 1 | 2 | 3 | 4
  darkMode: boolean
  isBusy: boolean
  enabled: boolean
}

function buildDnaHelixGroup(
  primaryMat: THREE.Material,
  accentMat: THREE.Material,
  nodeMat: THREE.Material,
  isMobile: boolean,
): THREE.Group {
  const group = new THREE.Group()
  const turns = 2.0
  const height = 4.5
  const radius = 0.84
  const segments = isMobile ? 28 : 56

  const ptsA: THREE.Vector3[] = []
  const ptsB: THREE.Vector3[] = []
  for (let i = 0; i <= segments; i++) {
    const t = i / segments
    const angle = t * Math.PI * 2 * turns
    const y = (t - 0.5) * height
    ptsA.push(new THREE.Vector3(Math.cos(angle) * radius, y, Math.sin(angle) * radius))
    ptsB.push(new THREE.Vector3(Math.cos(angle + Math.PI) * radius, y, Math.sin(angle + Math.PI) * radius))
  }

  const radialSegs = isMobile ? 6 : 10
  group.add(
    new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(ptsA), segments, 0.065, radialSegs, false), primaryMat),
    new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(ptsB), segments, 0.065, radialSegs, false), primaryMat),
  )

  const rungGeo = new THREE.CylinderGeometry(0.032, 0.032, radius * 2, isMobile ? 6 : 8)
  const beadGeo = new THREE.SphereGeometry(0.095, isMobile ? 8 : 12, isMobile ? 8 : 12)
  const rungCount = isMobile ? 9 : 13
  for (let i = 1; i < rungCount; i++) {
    const t = i / rungCount
    const angle = t * Math.PI * 2 * turns
    const y = (t - 0.5) * height

    const rung = new THREE.Mesh(rungGeo, accentMat)
    rung.position.set(0, y, 0)
    rung.rotation.z = Math.PI / 2
    rung.rotation.y = -angle
    group.add(rung)

    const b1 = new THREE.Mesh(beadGeo, nodeMat)
    b1.position.set(Math.cos(angle) * radius, y, Math.sin(angle) * radius)
    const b2 = new THREE.Mesh(beadGeo, nodeMat)
    b2.position.set(Math.cos(angle + Math.PI) * radius, y, Math.sin(angle + Math.PI) * radius)
    group.add(b1, b2)
  }

  group.rotation.z = 0.34
  return group
}

function buildCapsidGroup(
  primaryMat: THREE.Material,
  wireMat: THREE.Material,
  spikeMat: THREE.Material,
  isMobile: boolean,
): THREE.Group {
  const group = new THREE.Group()
  const detail = isMobile ? 0 : 1
  group.add(
    new THREE.Mesh(new THREE.IcosahedronGeometry(1.3, detail), primaryMat),
    new THREE.Mesh(new THREE.IcosahedronGeometry(1.42, detail), wireMat),
  )

  const spikeRef = new THREE.IcosahedronGeometry(1.4, 0)
  const posAttr = spikeRef.attributes.position
  const seen = new Set<string>()
  const stemGeo = new THREE.CylinderGeometry(0.03, 0.05, 0.34, 6)
  const capGeo = new THREE.SphereGeometry(0.09, 8, 8)
  const up = new THREE.Vector3(0, 1, 0)

  for (let i = 0; i < posAttr.count; i++) {
    const v = new THREE.Vector3().fromBufferAttribute(posAttr, i)
    const key = `${v.x.toFixed(2)},${v.y.toFixed(2)},${v.z.toFixed(2)}`
    if (seen.has(key)) continue
    seen.add(key)

    const dir = v.clone().normalize()
    const spike = new THREE.Group()
    const stem = new THREE.Mesh(stemGeo, spikeMat)
    stem.position.y = 0.17
    const cap = new THREE.Mesh(capGeo, spikeMat)
    cap.position.y = 0.36
    spike.add(stem, cap)

    spike.position.copy(dir.clone().multiplyScalar(1.35))
    spike.quaternion.setFromUnitVectors(up, dir)
    group.add(spike)
  }
  spikeRef.dispose()

  const ring = new THREE.Mesh(new THREE.TorusGeometry(2.05, 0.026, 8, isMobile ? 36 : 64), wireMat)
  ring.rotation.x = Math.PI / 2.6
  group.add(ring)
  return group
}

function buildClinicalLatticeGroup(
  primaryMat: THREE.Material,
  wireMat: THREE.Material,
  accentMat: THREE.Material,
  isMobile: boolean,
): THREE.Group {
  const group = new THREE.Group()
  const knot = new THREE.Mesh(
    new THREE.TorusKnotGeometry(1.06, 0.24, isMobile ? 64 : 112, isMobile ? 12 : 20, 2, 3),
    primaryMat,
  )
  const outer = new THREE.Mesh(new THREE.OctahedronGeometry(2.05, 0), wireMat)
  const halo = new THREE.Mesh(new THREE.TorusGeometry(1.85, 0.028, 10, isMobile ? 36 : 72), accentMat)
  halo.rotation.x = Math.PI / 3
  halo.rotation.y = Math.PI / 5
  group.add(knot, outer, halo)
  return group
}

export function ThreeBackdrop({
  department,
  step,
  darkMode,
  isBusy,
  enabled,
}: ThreeBackdropProps) {
  const mountRef = useRef<HTMLDivElement | null>(null)
  const stateRef = useRef({ department, step, darkMode, isBusy })
  stateRef.current = { department, step, darkMode, isBusy }

  useEffect(() => {
    if (!enabled || !mountRef.current) return
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return

    const container = mountRef.current
    const isMobile = window.innerWidth < 768

    let renderer: THREE.WebGLRenderer
    try {
      renderer = new THREE.WebGLRenderer({
        antialias: !isMobile,
        alpha: true,
        powerPreference: 'high-performance',
      })
    } catch {
      return
    }

    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2))
    renderer.setSize(container.clientWidth, container.clientHeight)
    renderer.setClearColor(0x000000, 0)
    renderer.toneMapping = THREE.ACESFilmicToneMapping
    renderer.toneMappingExposure = 1.05
    container.innerHTML = ''
    container.appendChild(renderer.domElement)

    const scene = new THREE.Scene()
    const pmrem = new THREE.PMREMGenerator(renderer)
    const envTarget = pmrem.fromScene(new RoomEnvironment(), 0.04)
    scene.environment = envTarget.texture

    const camera = new THREE.PerspectiveCamera(
      isMobile ? 52 : 42,
      Math.max(container.clientWidth, 1) / Math.max(container.clientHeight, 1),
      0.1,
      100,
    )
    camera.position.copy(SCROLL_KEYFRAMES.startPos)

    // Studio three-point lighting
    const ambient = new THREE.AmbientLight(0xffffff, darkMode ? 0.55 : 0.95)
    const keyLight = new THREE.DirectionalLight(0x14b8a6, darkMode ? 1.8 : 1.3)
    keyLight.position.set(5, 6, 6)
    const rimLight = new THREE.PointLight(0x0284c7, darkMode ? 2.2 : 1.2, 24)
    rimLight.position.set(-6, -3, 4)
    scene.add(ambient, keyLight, rimLight)

    const palette = darkMode ? THEME_PALETTE.dark : THEME_PALETTE.light
    const primaryMat = new THREE.MeshPhysicalMaterial({
      color: new THREE.Color(palette.primary),
      roughness: 0.18,
      metalness: 0.2,
      clearcoat: 1.0,
      clearcoatRoughness: 0.12,
      iridescence: 0.65,
      iridescenceIOR: 1.35,
      transparent: true,
      opacity: palette.primaryOpacity,
    })
    const accentMat = new THREE.MeshStandardMaterial({
      color: new THREE.Color(palette.accent),
      roughness: 0.25,
      metalness: 0.35,
      transparent: true,
      opacity: palette.primaryOpacity + 0.08,
    })
    const nodeMat = new THREE.MeshStandardMaterial({
      color: new THREE.Color('#0D9488'),
      roughness: 0.2,
      metalness: 0.45,
      transparent: true,
      opacity: palette.primaryOpacity + 0.14,
    })
    const wireMat = new THREE.MeshBasicMaterial({
      color: new THREE.Color(palette.primary),
      wireframe: true,
      transparent: true,
      opacity: palette.wireOpacity,
    })

    // Department sculptures positioned subtly off-center
    const heroRoot = new THREE.Group()
    heroRoot.position.set(isMobile ? 1.6 : 3.4, 0.2, -1.4)
    scene.add(heroRoot)

    const dnaGroup = buildDnaHelixGroup(primaryMat, accentMat, nodeMat, isMobile)
    const capsidGroup = buildCapsidGroup(primaryMat, wireMat, nodeMat, isMobile)
    const latticeGroup = buildClinicalLatticeGroup(primaryMat, wireMat, accentMat, isMobile)
    heroRoot.add(dnaGroup, capsidGroup, latticeGroup)

    const leftOrb = new THREE.Mesh(new THREE.IcosahedronGeometry(0.95, 1), wireMat)
    leftOrb.position.set(-4.6, -1.7, -2.8)
    scene.add(leftOrb)

    // Adaptive particle network density (lighter on mobile for 60 FPS)
    const particleCount = isMobile ? 36 : 84
    const pPositions = new Float32Array(particleCount * 3)
    for (let i = 0; i < particleCount; i++) {
      pPositions[i * 3] = (Math.random() - 0.5) * 18
      pPositions[i * 3 + 1] = (Math.random() - 0.5) * 11
      pPositions[i * 3 + 2] = (Math.random() - 0.5) * 7 - 2
    }
    const particleGeo = new THREE.BufferGeometry()
    particleGeo.setAttribute('position', new THREE.BufferAttribute(pPositions, 3))
    const particleMat = new THREE.PointsMaterial({
      color: new THREE.Color(palette.particle),
      size: isMobile ? 0.095 : 0.078,
      transparent: true,
      opacity: palette.particleOpacity,
    })
    const particles = new THREE.Points(particleGeo, particleMat)
    scene.add(particles)

    // Mouse parallax & scroll progress trackers
    const pointer = { x: 0, y: 0 }
    let targetScrollProgress = 0
    let smoothScrollProgress = 0

    const onPointerMove = (e: PointerEvent) => {
      pointer.x = (e.clientX / Math.max(window.innerWidth, 1) - 0.5) * 2
      pointer.y = (e.clientY / Math.max(window.innerHeight, 1) - 0.5) * 2
    }
    const onScroll = () => {
      const maxScroll = Math.max(document.documentElement.scrollHeight - window.innerHeight, 1)
      targetScrollProgress = Math.max(0, Math.min(1, window.scrollY / maxScroll))
    }

    window.addEventListener('pointermove', onPointerMove, { passive: true })
    window.addEventListener('scroll', onScroll, { passive: true })
    onScroll()

    const onResize = () => {
      const w = Math.max(container.clientWidth, 1)
      const h = Math.max(container.clientHeight, 1)
      camera.fov = w < 768 ? 52 : 42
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
    const clock = new THREE.Clock()
    const scrollCamPos = new THREE.Vector3()
    const scaleVec = new THREE.Vector3()

    const animate = () => {
      rafId = requestAnimationFrame(animate)
      if (paused) return

      const dt = Math.min(clock.getDelta(), 0.05)
      const elapsed = clock.elapsedTime
      const cur = stateRef.current
      const pal = cur.darkMode ? THEME_PALETTE.dark : THEME_PALETTE.light

      // Smooth scroll interpolation (lerp)
      smoothScrollProgress += (targetScrollProgress - smoothScrollProgress) * 0.07

      // Theme palette transitions
      primaryMat.opacity += (pal.primaryOpacity - primaryMat.opacity) * 0.08
      wireMat.opacity += (pal.wireOpacity - wireMat.opacity) * 0.08
      particleMat.opacity += (pal.particleOpacity - particleMat.opacity) * 0.08
      primaryMat.color.set(pal.primary)
      accentMat.color.set(pal.accent)
      wireMat.color.set(pal.primary)
      particleMat.color.set(pal.particle)
      rimLight.color.set(pal.rim)

      // Smoothly morph department sculpture
      const showDna = cur.department === 'theriogenology' ? 1 : 0.001
      const showCapsid =
        cur.department === 'infectious_diseases' || cur.department === 'pathology_parasitology'
          ? 1
          : 0.001
      const showLattice = cur.department === 'meat_hygiene' ? 1 : 0.001

      dnaGroup.scale.lerp(scaleVec.set(showDna, showDna, showDna), 0.08)
      capsidGroup.scale.lerp(scaleVec.set(showCapsid, showCapsid, showCapsid), 0.08)
      latticeGroup.scale.lerp(scaleVec.set(showLattice, showLattice, showLattice), 0.08)

      dnaGroup.visible = dnaGroup.scale.x > 0.02
      capsidGroup.visible = capsidGroup.scale.x > 0.02
      latticeGroup.visible = latticeGroup.scale.x > 0.02

      // Step + scroll-driven hero positioning & twist
      const baseX = (window.innerWidth < 768 ? 1.6 : 3.4) + (cur.step - 1) * 0.15
      const scrollYShift = -smoothScrollProgress * 1.15
      heroRoot.position.x += (baseX - smoothScrollProgress * 0.65 - heroRoot.position.x) * 0.05
      heroRoot.position.y +=
        (0.2 + scrollYShift + Math.sin(elapsed * 0.7) * 0.18 - heroRoot.position.y) * 0.06

      const speed = cur.isBusy ? 1.45 : 0.38
      heroRoot.rotation.y += dt * speed
      heroRoot.rotation.x =
        Math.sin(elapsed * 0.4) * 0.14 + smoothScrollProgress * SCROLL_KEYFRAMES.scrollTiltX

      leftOrb.rotation.y -= dt * 0.24
      leftOrb.position.y = -1.7 + smoothScrollProgress * 1.4
      particles.rotation.y = elapsed * 0.03 + smoothScrollProgress * 0.35

      // Scroll-interpolated camera + smooth mouse parallax
      scrollCamPos.lerpVectors(
        SCROLL_KEYFRAMES.startPos,
        SCROLL_KEYFRAMES.endPos,
        smoothScrollProgress,
      )
      camera.position.x += (scrollCamPos.x + pointer.x * 0.55 - camera.position.x) * 0.06
      camera.position.y += (scrollCamPos.y - pointer.y * 0.35 - camera.position.y) * 0.06
      camera.position.z += (scrollCamPos.z - camera.position.z) * 0.06
      camera.lookAt(0, -smoothScrollProgress * 0.45, -1)

      renderer.render(scene, camera)
    }

    animate()

    return () => {
      cancelAnimationFrame(rafId)
      window.removeEventListener('pointermove', onPointerMove)
      window.removeEventListener('scroll', onScroll)
      window.removeEventListener('resize', onResize)
      document.removeEventListener('visibilitychange', onVisibility)

      scene.traverse((obj) => {
        if (obj instanceof THREE.Mesh || obj instanceof THREE.Points) {
          obj.geometry.dispose()
        }
      })
      primaryMat.dispose()
      accentMat.dispose()
      nodeMat.dispose()
      wireMat.dispose()
      particleMat.dispose()
      envTarget.dispose()
      pmrem.dispose()
      renderer.dispose()
      if (renderer.domElement.parentNode === container) {
        container.removeChild(renderer.domElement)
      }
    }
  }, [enabled])

  if (!enabled) return null

  return (
    <div
      ref={mountRef}
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 z-0 overflow-hidden"
    />
  )
}
