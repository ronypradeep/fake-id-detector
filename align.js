const cornerLabels = ['Top left', 'Top right', 'Bottom right', 'Bottom left']
const arrowSteps = {
  ArrowUp: [0, -1],
  ArrowDown: [0, 1],
  ArrowRight: [1, 0],
  ArrowLeft: [-1, 0]
}

function clamp(value, limit) {
  return Math.max(0, Math.min(limit, value))
}

function cornersInOrder(corners) {
  return corners.every(([x, y], index) => {
    const [nextX, nextY] = corners[(index + 1) % 4]
    const [farX, farY] = corners[(index + 2) % 4]
    return (nextX - x) * (farY - y) - (nextY - y) * (farX - x) > 100
  })
}

function alignPhoto(image, submit) {
  const dialog = document.getElementById('align')
  const stage = document.getElementById('stage')
  const canvas = document.getElementById('photo')
  const warning = document.getElementById('warning')
  const context = canvas.getContext('2d')
  const rotate = document.getElementById('rotate')
  const apply = document.getElementById('apply')
  const cancel = document.getElementById('back')
  let turns = 0
  let points = []

  function updateFrame() {
    warning.textContent = ''
    points.forEach(([x, y], index) => {
      handles[index].style.left = x * 100 + '%'
      handles[index].style.top = y * 100 + '%'
    })
    const outline = points.map(([x, y]) => [100 * x, 100 * y].join(',')).join(' ')
    stage.querySelector('polygon').setAttribute('points', outline)
  }

  function moveCorner(index, x, y) {
    points[index] = [clamp(x, 1), clamp(y, 1)]
    updateFrame()
  }

  function createHandle(label, index) {
    const button = document.createElement('button')
    button.setAttribute('aria-label', label + ' corner')
    button.onpointerdown = event => button.setPointerCapture(event.pointerId)
    button.onpointermove = event => {
      if (!button.hasPointerCapture(event.pointerId)) return
      const area = canvas.getBoundingClientRect()
      const x = (event.clientX - area.left) / area.width
      const y = (event.clientY - area.top) / area.height
      moveCorner(index, x, y)
    }
    button.onkeydown = event => {
      const step = arrowSteps[event.key]
      if (!step) return
      event.preventDefault()
      const [x, y] = points[index]
      moveCorner(index, x + step[0] / canvas.width, y + step[1] / canvas.height)
    }
    stage.append(button)
    return button
  }

  function drawPhoto() {
    const scale = Math.min(1, 2400 / Math.max(image.width, image.height))
    const width = Math.round(image.width * scale)
    const height = Math.round(image.height * scale)
    canvas.width = turns % 2 ? height : width
    canvas.height = turns % 2 ? width : height
    context.translate(canvas.width / 2, canvas.height / 2)
    context.rotate(turns * Math.PI / 2)
    context.drawImage(image, -width / 2, -height / 2, width, height)
    points = [[0, 0], [1, 0], [1, 1], [0, 1]]
    updateFrame()
  }

  const handles = cornerLabels.map(createHandle)
  rotate.onclick = () => {
    turns = (turns + 1) % 4
    drawPhoto()
  }
  cancel.onclick = () => dialog.close()
  apply.onclick = () => {
    const corners = points.map(([x, y]) => [x * canvas.width, y * canvas.height])
    if (!cornersInOrder(corners)) {
      warning.textContent = 'Keep the four corners in order, without crossing any edges.'
      return
    }
    const photo = rectify(canvas, corners)
    dialog.close()
    submit(photo)
  }
  dialog.onclose = () => {
    handles.forEach(handle => handle.remove())
    canvas.width = 1
    for (const button of [rotate, apply, cancel]) button.onclick = null
    dialog.onclose = null
  }

  drawPhoto()
  dialog.showModal()
}

function perspectiveMap([[x0, y0], [x1, y1], [x2, y2], [x3, y3]]) {
  const dx = x0 - x1 + x2 - x3
  const dy = y0 - y1 + y2 - y3
  const a = x1 - x2
  const b = x3 - x2
  const c = y1 - y2
  const d = y3 - y2
  const determinant = a * d - b * c
  const g = (dx * d - b * dy) / determinant
  const h = (a * dy - dx * c) / determinant

  return (u, v) => {
    const divisor = g * u + h * v + 1
    const x = (x1 - x0 + g * x1) * u + (x3 - x0 + h * x3) * v + x0
    const y = (y1 - y0 + g * y1) * u + (y3 - y0 + h * y3) * v + y0
    return [x / divisor - 0.5, y / divisor - 0.5]
  }
}

function copyPixel(source, target, offset, point) {
  const { data, width, height } = source
  const x = clamp(point[0], width - 1)
  const y = clamp(point[1], height - 1)
  const left = Math.floor(x)
  const top = Math.floor(y)
  const right = Math.min(left + 1, width - 1)
  const bottom = Math.min(top + 1, height - 1)
  const dx = x - left
  const dy = y - top

  for (let channel = 0; channel < 3; channel++) {
    const topRow = 4 * top * width + channel
    const bottomRow = 4 * bottom * width + channel
    const above = (1 - dx) * data[topRow + 4 * left] + dx * data[topRow + 4 * right]
    const below = (1 - dx) * data[bottomRow + 4 * left] + dx * data[bottomRow + 4 * right]
    target[offset + channel] = (1 - dy) * above + dy * below
  }
  target[offset + 3] = 255
}

function distance([x1, y1], [x2, y2]) {
  return Math.hypot(x2 - x1, y2 - y1)
}

function rectify(canvas, corners) {
  const source = canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height)
  const output = document.createElement('canvas')
  output.width = 800
  output.height = 500
  const context = output.getContext('2d')
  const pixels = context.createImageData(output.width, output.height)
  const mapPoint = perspectiveMap(corners)

  for (let row = 0; row < output.height; row++) {
    const v = (row + 0.5) / output.height
    for (let column = 0; column < output.width; column++) {
      const u = (column + 0.5) / output.width
      const offset = 4 * (row * output.width + column)
      copyPixel(source, pixels.data, offset, mapPoint(u, v))
    }
  }
  context.putImageData(pixels, 0, 0)
  const [topLeft, topRight, bottomRight, bottomLeft] = corners
  return {
    src: output.toDataURL(),
    width: (distance(topLeft, topRight) + distance(bottomLeft, bottomRight)) / 2,
    height: (distance(topLeft, bottomLeft) + distance(topRight, bottomRight)) / 2
  }
}
