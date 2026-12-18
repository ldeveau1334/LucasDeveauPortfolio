import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import type { Atlas, RunResult } from './api'
import geometry from './regionGeometry.json'

// This file and regionGeometry.json are the only parts that know what the brain looks like.
// It needs nothing from the model beyond the API response, so it can be swapped out.

type Point = [number, number, number]
interface RegionGeometry {
  left: number[]
  right: number[]
  radius: number
  deep: boolean
}

interface Node {
  id: string
  mesh: THREE.Mesh<THREE.SphereGeometry, THREE.MeshStandardMaterial>
  radius: number
  deep: boolean
  baseline: number
  /** Position of this hemisphere in an activity row. */
  column: number
  change: number
}

const SEGMENTS = 12
const PULSES = 2
const VISIBLE_SIGNAL = 0.01

const REST = new THREE.Color('#8b93a7')
const RISE = new THREE.Color('#ff8a1f')
const PEAK = new THREE.Color('#fff0a8')
const FALL = new THREE.Color('#2f7bff')
const EXCITE = new THREE.Color('#ffb454')
const INHIBIT = new THREE.Color('#5aa2ff')
const MODULATE = new THREE.Color('#59d68c')

/** Anatomical millimetres (right, front, up) to screen axes (right, up, towards the viewer). */
const toScene = ([x, y, z]: Point) => new THREE.Vector3(x, z, -y)

export class BrainScene {
  private readonly renderer: THREE.WebGLRenderer
  private readonly scene = new THREE.Scene()
  private readonly camera = new THREE.PerspectiveCamera(40, 1, 1, 2000)
  private readonly controls: OrbitControls
  private readonly nodes: Node[] = []
  private readonly curves: THREE.Vector3[][] = []
  private readonly colors: THREE.Color[] = []
  private readonly lines: THREE.LineSegments<THREE.BufferGeometry, THREE.LineBasicMaterial>
  private readonly pulses: THREE.Points<THREE.BufferGeometry, THREE.PointsMaterial>
  private readonly ring: THREE.Mesh<THREE.RingGeometry, THREE.MeshBasicMaterial>[]
  private readonly observer: ResizeObserver
  private selected: string | null = null
  private pressed: { x: number; y: number } | null = null
  private readonly container: HTMLElement
  private readonly onSelect: (id: string) => void

  /** Throws if WebGL is unavailable. */
  constructor(container: HTMLElement, atlas: Atlas, onSelect: (id: string) => void) {
    this.container = container
    this.onSelect = onSelect
    this.renderer = new THREE.WebGLRenderer({ antialias: true })
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 2))
    container.append(this.renderer.domElement)
    // A solid background matters: on a transparent canvas, idle additive lines show up black.
    this.scene.background = new THREE.Color(getComputedStyle(document.body).backgroundColor)

    this.camera.position.set(-230, 110, -190)
    this.controls = new OrbitControls(this.camera, this.renderer.domElement)
    this.controls.target.set(0, 8, 17)
    this.controls.enablePan = false
    this.controls.minDistance = 120
    this.controls.maxDistance = 600
    this.controls.update()

    this.scene.add(new THREE.HemisphereLight('#ffffff', '#5a6075', 2.4))
    this.addShell()
    atlas.regions.forEach((region, index) => this.addRegion(region.id, region.baseline, index))

    for (const c of atlas.connections) {
      for (const side of ['left', 'right'] as const) {
        const from = c.crossing === 'opposite' ? (side === 'left' ? 'right' : 'left') : side
        this.curves.push(this.curve(shape(c.source)[from], shape(c.target)[side]))
        this.colors.push(c.modulatory ? MODULATE : c.type === 'inhibitory' ? INHIBIT : EXCITE)
      }
    }
    this.lines = this.buildLines()
    this.pulses = this.buildPulses()
    this.ring = [0, 1].map(() => {
      const ring = new THREE.Mesh(
        new THREE.RingGeometry(1.35, 1.55, 40),
        new THREE.MeshBasicMaterial({ color: '#ffffff', depthTest: false, transparent: true }),
      )
      ring.visible = false
      ring.renderOrder = 5
      this.scene.add(ring)
      return ring
    })

    const canvas = this.renderer.domElement
    canvas.addEventListener('pointerdown', this.handleDown)
    canvas.addEventListener('pointerup', this.handleUp)
    this.observer = new ResizeObserver(() => this.resize())
    this.observer.observe(container)
    this.resize()
  }

  /** Draw the run at a (fractional) step. With no run, every region is at rest. */
  render(run: RunResult | null, position: number) {
    const low = Math.floor(position)
    const high = run ? Math.min(low + 1, run.steps - 1) : 0
    const mix = position - low
    const at = (rows: number[][], column: number) =>
      rows[low][column] * (1 - mix) + rows[high][column] * mix

    for (const node of this.nodes) {
      node.change = run ? at(run.activity, node.column) - node.baseline : 0
      this.paint(node)
    }
    this.paintSignals(run ? (index) => at(run.connection_signals, index) : () => 0, position)
    this.placeRings()
    this.renderer.render(this.scene, this.camera)
  }

  select(id: string | null) {
    this.selected = id
  }

  /** Keyboard control: turn by angles in radians, zoom by a factor. */
  move(turn: number, tilt: number, zoom: number) {
    const offset = this.camera.position.clone().sub(this.controls.target)
    const s = new THREE.Spherical().setFromVector3(offset)
    s.theta += turn
    s.phi = THREE.MathUtils.clamp(s.phi + tilt, 0.05, Math.PI - 0.05)
    s.radius = THREE.MathUtils.clamp(s.radius * zoom, this.controls.minDistance, this.controls.maxDistance)
    this.camera.position.setFromSpherical(s).add(this.controls.target)
    this.controls.update()
  }

  dispose() {
    this.observer.disconnect()
    this.controls.dispose()
    this.scene.traverse((object) => {
      if (object instanceof THREE.Mesh || object instanceof THREE.Line || object instanceof THREE.Points) {
        object.geometry.dispose()
        object.material.dispose()
      }
    })
    this.pulses.material.map?.dispose()
    this.renderer.dispose()
    this.renderer.domElement.remove()
  }

  private addShell() {
    const material = () =>
      new THREE.MeshStandardMaterial({
        color: '#aab4d0',
        transparent: true,
        opacity: 0.1,
        depthWrite: false,
        roughness: 0.6,
      })
    const ellipsoid = (center: Point, size: Point) => {
      const mesh = new THREE.Mesh(new THREE.SphereGeometry(1, 48, 32), material())
      mesh.position.copy(toScene(center))
      mesh.scale.set(size[0], size[2], size[1])
      this.scene.add(mesh)
    }
    for (const side of [-1, 1]) {
      ellipsoid([side * 34, -17, 16], [36, 88, 60])
      ellipsoid([side * 24, -62, -34], [27, 28, 20])
    }
    ellipsoid([0, -32, -34], [12, 13, 36])
  }

  private addRegion(id: string, baseline: number, index: number) {
    const { left, right, radius, deep } = shape(id)
    ;[left, right].forEach((center, side) => {
      const mesh = new THREE.Mesh(
        new THREE.SphereGeometry(radius, 24, 16),
        new THREE.MeshStandardMaterial({ color: REST, transparent: true, roughness: 0.5 }),
      )
      mesh.position.copy(toScene(center as Point))
      this.scene.add(mesh)
      this.nodes.push({ id, mesh, radius, deep, baseline, column: index * 2 + side, change: 0 })
    })
  }

  private paint({ mesh, change, deep }: Node) {
    const material = mesh.material
    const amount = Math.min(1, Math.abs(change) / (change < 0 ? 0.2 : 0.7))
    if (change < 0) material.color.lerpColors(REST, FALL, Math.sqrt(amount))
    else if (amount < 0.5) material.color.lerpColors(REST, RISE, amount * 2)
    else material.color.lerpColors(RISE, PEAK, amount * 2 - 1)
    material.emissive.copy(material.color)
    material.emissiveIntensity = amount * 0.7
    material.opacity = 0.35 + 0.65 * Math.min(1, amount * 3)
    // Increases swell and decreases shrink, so the difference does not rest on colour alone.
    mesh.scale.setScalar(change < 0 ? 1 - 0.45 * amount : 1 + 0.45 * amount)
    // Active deep structures are drawn over the surface ones so they are never hidden.
    const onTop = deep && amount > 0.05
    material.depthTest = !onTop
    mesh.renderOrder = onTop ? 3 : 1
  }

  private curve(from: number[], to: number[]): THREE.Vector3[] {
    const a = toScene(from as Point)
    const b = toScene(to as Point)
    const middle = a.clone().add(b).multiplyScalar(0.5)
    const bend = middle.clone().sub(this.controls.target).normalize()
    middle.addScaledVector(bend, a.distanceTo(b) * 0.2)
    return new THREE.QuadraticBezierCurve3(a, middle, b).getPoints(SEGMENTS)
  }

  private buildLines() {
    const points = this.curves.flatMap((curve) =>
      curve.slice(1).flatMap((point, i) => [curve[i], point]),
    )
    const buffer = new THREE.BufferGeometry().setFromPoints(points)
    buffer.setAttribute('color', new THREE.BufferAttribute(new Float32Array(points.length * 3), 3))
    const lines = new THREE.LineSegments(
      buffer,
      new THREE.LineBasicMaterial({
        vertexColors: true,
        transparent: true,
        blending: THREE.AdditiveBlending,
        depthTest: false,
        depthWrite: false,
      }),
    )
    lines.renderOrder = 2
    lines.frustumCulled = false
    this.scene.add(lines)
    return lines
  }

  private buildPulses() {
    const count = this.curves.length * PULSES
    const buffer = new THREE.BufferGeometry()
    buffer.setAttribute('position', new THREE.BufferAttribute(new Float32Array(count * 3), 3))
    buffer.setAttribute('color', new THREE.BufferAttribute(new Float32Array(count * 3), 3))
    const pulses = new THREE.Points(
      buffer,
      new THREE.PointsMaterial({
        size: 7,
        map: dotTexture(),
        vertexColors: true,
        transparent: true,
        blending: THREE.AdditiveBlending,
        depthTest: false,
        depthWrite: false,
      }),
    )
    pulses.renderOrder = 4
    pulses.frustumCulled = false
    this.scene.add(pulses)
    return pulses
  }

  private paintSignals(signal: (index: number) => number, position: number) {
    const lineColor = this.lines.geometry.getAttribute('color') as THREE.BufferAttribute
    const pulseColor = this.pulses.geometry.getAttribute('color') as THREE.BufferAttribute
    const pulsePosition = this.pulses.geometry.getAttribute('position') as THREE.BufferAttribute
    const point = new THREE.Vector3()
    this.curves.forEach((curve, index) => {
      const strength = Math.abs(signal(index))
      const level = strength < VISIBLE_SIGNAL ? 0 : Math.min(1, Math.sqrt(strength * 4))
      const { r, g, b } = this.colors[index]
      const vertices = SEGMENTS * 2
      for (let i = 0; i < vertices; i++) {
        lineColor.setXYZ(index * vertices + i, r * level * 0.35, g * level * 0.35, b * level * 0.35)
      }
      for (let i = 0; i < PULSES; i++) {
        // Pulses move with the timeline, so pausing and scrubbing affect them too.
        const along = (position / 30 + i / PULSES + index * 0.137) % 1
        const at = along * SEGMENTS
        const segment = Math.floor(at)
        point.lerpVectors(curve[segment], curve[segment + 1], at - segment)
        pulsePosition.setXYZ(index * PULSES + i, point.x, point.y, point.z)
        pulseColor.setXYZ(index * PULSES + i, r * level, g * level, b * level)
      }
    })
    lineColor.needsUpdate = pulseColor.needsUpdate = pulsePosition.needsUpdate = true
  }

  private placeRings() {
    const chosen = this.nodes.filter((node) => node.id === this.selected)
    this.ring.forEach((ring, side) => {
      const node = chosen[side]
      ring.visible = Boolean(node)
      if (!node) return
      ring.position.copy(node.mesh.position)
      ring.quaternion.copy(this.camera.quaternion)
      ring.scale.setScalar(node.radius * Math.max(1, node.mesh.scale.x))
    })
  }

  private readonly handleDown = (event: PointerEvent) => {
    this.pressed = { x: event.clientX, y: event.clientY }
  }

  private readonly handleUp = (event: PointerEvent) => {
    const start = this.pressed
    this.pressed = null
    // A drag turns the brain; only a still press selects.
    if (!start || Math.hypot(event.clientX - start.x, event.clientY - start.y) > 5) return
    const box = this.renderer.domElement.getBoundingClientRect()
    const pointer = new THREE.Vector2(
      ((event.clientX - box.left) / box.width) * 2 - 1,
      1 - ((event.clientY - box.top) / box.height) * 2,
    )
    const ray = new THREE.Raycaster()
    ray.setFromCamera(pointer, this.camera)
    const hits = ray
      .intersectObjects(this.nodes.map((node) => node.mesh), false)
      .map((hit) => this.nodes.find((node) => node.mesh === hit.object)!)
    // Choose what is seen on top: active deep structures first, then the nearest.
    const hit = hits.find((node) => node.mesh.renderOrder === 3) ?? hits[0]
    if (hit) this.onSelect(hit.id)
  }

  private resize() {
    const { clientWidth: width, clientHeight: height } = this.container
    if (!width || !height) return
    this.renderer.setSize(width, height)
    this.camera.aspect = width / height
    this.camera.updateProjectionMatrix()
  }
}

function shape(id: string): RegionGeometry {
  const found = (geometry as Record<string, RegionGeometry>)[id]
  if (!found) throw new Error(`No geometry for region ${id}`)
  return found
}

function dotTexture() {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = 32
  const context = canvas.getContext('2d')!
  const gradient = context.createRadialGradient(16, 16, 0, 16, 16, 16)
  gradient.addColorStop(0, 'rgba(255,255,255,1)')
  gradient.addColorStop(1, 'rgba(255,255,255,0)')
  context.fillStyle = gradient
  context.fillRect(0, 0, 32, 32)
  return new THREE.CanvasTexture(canvas)
}
