const byId = id => document.getElementById(id)
const home = byId('home')
const result = byId('result')
const errorMessage = byId('error')
const dropArea = byId('drop')
const cameraDialog = byId('live')
const video = cameraDialog.querySelector('video')
const maxFileSize = 10 * 1024 * 1024
const imageTypes = ['image/jpeg', 'image/png', 'image/webp']
let uploadUrl = null
let busy = false

const icons = {
  upload: 'M12 16V3m-5 5 5-5 5 5M4 15v5h16v-5',
  camera: 'M3 7h4l2-3h6l2 3h4v13H3z M16 13a4 4 0 1 1-8 0 4 4 0 1 1 8 0',
  help: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 5 2q-2 1-2 3m0 3h.1',
  lock: 'M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3m-4 5v2',
  right: 'M9 6l6 6-6 6'
}

for (const icon of document.querySelectorAll('[data-icon]')) {
  const path = icons[icon.dataset.icon]
  icon.innerHTML = `
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true"
         stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
      <path d="${path}"/>
    </svg>`
}

function highlightRegion([label, x, y, width, height]) {
  const box = document.createElementNS('http://www.w3.org/2000/svg', 'rect')
  box.setAttribute('aria-label', label)
  for (const [key, value] of Object.entries({ x, y, width, height, rx: 3 })) {
    box.setAttribute(key, value)
  }
  byId('highlights').append(box)
}

function showComparison(report) {
  const comparison = byId('comparison')
  comparison.open = false
  comparison.hidden = !report.known
  byId('highlights').replaceChildren()
  byId('scores').replaceChildren()
  if (!report.known) return

  byId('student').textContent = report.name
  const folder = report.reference_folder === 'issued' ? 'issued' : 'registry'
  byId('reference').src = folder + '/' + report.sid + '.png'

  report.zones.forEach((region, index) => {
    const row = document.createElement('div')
    const score = document.createElement('b')
    const percent = Math.round(Math.max(0, report.s[index]) * 100)
    row.textContent = region[0]
    score.textContent = percent + '%'

    if (report.weak.includes(index)) {
      row.classList.add('mismatch')
      score.prepend('Review · ')
      highlightRegion(region)
    }
    row.append(score)
    byId('scores').append(row)
  })
}

function showResult(report, image, original, sample) {
  const verdict = byId('verdict')
  verdict.textContent = report.verdict
  verdict.className = report.verdict.toLowerCase()
  byId('submitted').src = image.src
  byId('reasons').replaceChildren()
  for (const reason of report.reasons) {
    const item = document.createElement('li')
    item.textContent = reason
    byId('reasons').append(item)
  }
  byId('advice').textContent = report.verdict === 'Genuine'
    ? 'A duplicate can also match. Confirm the identity of the cardholder.'
    : 'Review the card manually before making an access decision.'

  showComparison(report)
  byId('save').hidden = !sample
  byId('save').href = image.src
  byId('adjust').hidden = sample
  byId('adjust').onclick = () => alignPhoto(original, crop => {
    scan(crop.src, { original, crop })
  })

  home.hidden = true
  result.hidden = false
  verdict.focus()
  window.scrollTo(0, 0)
}

async function checkCard(source, crop) {
  const response = await fetch(source)
  if (!response.ok) throw new Error('Image unavailable')
  const body = await response.blob()
  const headers = {}
  if (crop) {
    headers['X-Width'] = String(crop.width)
    headers['X-Height'] = String(crop.height)
  }
  const check = await fetch('/check', { method: 'POST', body, headers })
  if (check.status === 503) throw new Error('Registry unavailable')
  if (!check.ok) throw new Error('Invalid image')
  return check.json()
}

function clearUpload() {
  if (uploadUrl) URL.revokeObjectURL(uploadUrl)
  uploadUrl = null
}

async function scan(source, { sample = false, original = null, crop = null } = {}) {
  if (busy) return
  busy = true
  errorMessage.textContent = ''
  byId('again').disabled = true
  byId('adjust').disabled = true

  try {
    const image = new Image()
    image.src = source
    await image.decode()
    const report = await checkCard(source, crop)
    showResult(report, image, original || image, sample)
  } catch (error) {
    errorMessage.textContent = error.message === 'Registry unavailable'
      ? 'The registry is unavailable. Check your MySQL connection.'
      : 'Check the local server and try a valid JPG, PNG or WebP image.'
    if (!original) clearUpload()
  } finally {
    busy = false
    byId('again').disabled = false
    byId('adjust').disabled = false
  }
}

function upload(file) {
  if (!file || busy) return
  if (file.size > maxFileSize || !imageTypes.includes(file.type)) {
    errorMessage.textContent = 'Select a JPG, PNG or WebP up to 10 MB.'
    return
  }
  uploadUrl = URL.createObjectURL(file)
  scan(uploadUrl)
}

byId('again').onclick = () => {
  clearUpload()
  byId('submitted').removeAttribute('src')
  byId('save').removeAttribute('href')
  byId('adjust').onclick = null
  errorMessage.textContent = ''
  result.hidden = true
  home.hidden = false
  byId('browse').focus()
}

byId('help').onclick = () => byId('guide').showModal()
byId('browse').onclick = () => byId('file').click()

for (const button of document.querySelectorAll('#samples button')) {
  button.onclick = () => scan(button.querySelector('img').src, { sample: true })
}

for (const input of document.querySelectorAll('input[type=file]')) {
  input.onchange = () => {
    upload(input.files[0])
    input.value = ''
  }
}

dropArea.ondragover = event => {
  event.preventDefault()
  dropArea.classList.add('over')
}

dropArea.ondragleave = () => dropArea.classList.remove('over')
dropArea.ondrop = event => {
  event.preventDefault()
  dropArea.classList.remove('over')
  upload(event.dataTransfer.files[0])
}

byId('camera').onclick = async () => {
  if (/Android|iPhone|iPad/.test(navigator.userAgent)) {
    byId('capture').click()
    return
  }

  byId('camera').disabled = true
  try {
    video.srcObject = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: { ideal: 'environment' }, width: { ideal: 1600 } }
    })
    cameraDialog.showModal()
  } catch {
    errorMessage.textContent = 'Allow camera access or browse for a saved photo.'
  } finally {
    byId('camera').disabled = false
  }
}

cameraDialog.onclose = () => {
  video.srcObject?.getTracks().forEach(track => track.stop())
  video.srcObject = null
}

byId('cancel').onclick = () => cameraDialog.close()
byId('snap').onclick = () => {
  if (!video.videoWidth) return
  const canvas = document.createElement('canvas')
  canvas.width = Math.min(video.videoWidth, video.videoHeight * 1.6)
  canvas.height = canvas.width / 1.6
  const left = (video.videoWidth - canvas.width) / 2
  const top = (video.videoHeight - canvas.height) / 2
  canvas.getContext('2d').drawImage(video, -left, -top)
  cameraDialog.close()
  scan(canvas.toDataURL())
}
