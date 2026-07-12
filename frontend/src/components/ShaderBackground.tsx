import { useEffect, useRef } from 'react'

export default function ShaderBackground() {
  const canvasRef = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return

    const gl = canvas.getContext('webgl')
    if (!gl) return

    const vertexSource = `
      attribute vec2 position;
      void main() {
        gl_Position = vec4(position, 0.0, 1.0);
      }
    `

    const fragmentSource = `
      precision highp float;
      uniform float u_time;
      uniform vec2 u_resolution;

      void main() {
        vec2 uv = gl_FragCoord.xy / u_resolution.xy;
        float dist = distance(uv, vec2(0.5));
        float pulse = sin(u_time * 2.0) * 0.5 + 0.5;
        vec3 color = vec3(1.0, 0.55, 0.0);
        float ring = smoothstep(0.4, 0.41, dist) - smoothstep(0.42, 0.43, dist);
        ring *= pulse;
        vec3 finalColor = mix(vec3(0.06, 0.04, 0.02), color, ring * 0.4);
        float glow = exp(-dist * 4.0) * pulse;
        finalColor += color * glow * 0.2;
        gl_FragColor = vec4(finalColor, 1.0);
      }
    `

    const createShader = (gl: WebGLRenderingContext, type: number, source: string) => {
      const shader = gl.createShader(type)!
      gl.shaderSource(shader, source)
      gl.compileShader(shader)
      return shader
    }

    const program = gl.createProgram()!
    gl.attachShader(program, createShader(gl, gl.VERTEX_SHADER, vertexSource))
    gl.attachShader(program, createShader(gl, gl.FRAGMENT_SHADER, fragmentSource))
    gl.linkProgram(program)
    gl.useProgram(program)

    const positionBuffer = gl.createBuffer()
    gl.bindBuffer(gl.ARRAY_BUFFER, positionBuffer)
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW)

    const positionLocation = gl.getAttribLocation(program, 'position')
    gl.enableVertexAttribArray(positionLocation)
    gl.vertexAttribPointer(positionLocation, 2, gl.FLOAT, false, 0, 0)

    const uTimeLocation = gl.getUniformLocation(program, 'u_time')
    const uResLocation = gl.getUniformLocation(program, 'u_resolution')

    // Set canvas size once and on resize
    const resize = () => {
      canvas!.width = window.innerWidth
      canvas!.height = window.innerHeight
      gl.viewport(0, 0, canvas!.width, canvas!.height)
    }
    resize()
    window.addEventListener('resize', resize)

    let animId: number
    const renderShader = (time: number) => {
      gl.uniform1f(uTimeLocation, time * 0.001)
      gl.uniform2f(uResLocation, canvas!.width, canvas!.height)
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4)
      animId = requestAnimationFrame(renderShader)
    }
    animId = requestAnimationFrame(renderShader)

    return () => {
      cancelAnimationFrame(animId)
      window.removeEventListener('resize', resize)
    }
  }, [])

  return (
    <canvas
      ref={canvasRef}
      className="absolute inset-0 w-full h-full pointer-events-none"
      style={{ zIndex: 0 }}
    />
  )
}
