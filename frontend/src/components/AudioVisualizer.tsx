import { useEffect, useRef } from 'react'
import * as THREE from 'three'

export default function AudioVisualizer() {
  const containerRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const container = containerRef.current
    if (!container) return

    const scene = new THREE.Scene()
    const camera = new THREE.PerspectiveCamera(75, 2, 0.1, 1000)

    const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true })
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    container.appendChild(renderer.domElement)

    const barsGroup = new THREE.Group()
    const barCount = 30
    const bars: THREE.Mesh[] = []

    for (let i = 0; i < barCount; i++) {
      const geometry = new THREE.BoxGeometry(0.35, 1, 0.35)
      const material = new THREE.MeshPhongMaterial({
        color: 0xff8c00,
        emissive: 0xff8c00,
        emissiveIntensity: 0.4,
        transparent: true,
        opacity: 0.7,
      })
      const bar = new THREE.Mesh(geometry, material)
      bar.position.x = (i - barCount / 2) * 0.6
      barsGroup.add(bar)
      bars.push(bar)
    }
    scene.add(barsGroup)

    const light = new THREE.DirectionalLight(0xffffff, 1)
    light.position.set(0, 10, 10)
    scene.add(light)
    const ambientLight = new THREE.AmbientLight(0x404040)
    scene.add(ambientLight)
    camera.position.z = 18

    // ResizeObserver to track container size
    const ro = new ResizeObserver((entries) => {
      const { width, height } = entries[0].contentRect
      if (width === 0 || height === 0) return
      renderer.setSize(width, height)
      camera.aspect = width / height
      camera.updateProjectionMatrix()
    })
    ro.observe(container)

    let animId: number
    const animateThree = () => {
      animId = requestAnimationFrame(animateThree)
      const time = Date.now() * 0.002
      bars.forEach((bar, i) => {
        const noise = Math.sin(time + i * 0.25) * Math.cos(time * 0.4 + i * 0.15)
        const targetHeight = 1.5 + Math.abs(noise) * 12
        bar.scale.y = THREE.MathUtils.lerp(bar.scale.y, targetHeight, 0.08)
        const mi = 0.2 + Math.abs(noise)
        const mat = bar.material as THREE.MeshPhongMaterial
        mat.emissiveIntensity = mi
        mat.opacity = 0.4 + mi * 0.4
      })
      renderer.render(scene, camera)
    }
    animateThree()

    return () => {
      cancelAnimationFrame(animId)
      ro.disconnect()
      renderer.dispose()
    }
  }, [])

  return (
    <div
      ref={containerRef}
      className="flex-1 h-48 md:h-72 min-h-[180px]"
    />
  )
}
