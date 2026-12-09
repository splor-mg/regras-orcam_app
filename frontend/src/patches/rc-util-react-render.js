import { flushSync } from 'react-dom'
import { createRoot } from 'react-dom/client'

const MARK = '__rc_react_root__'
const HOST = '__rc_react_host__'

function mountTarget(container) {
  if (container && container.nodeType === 11) {
    let host = container[HOST]
    if (!host || !host.isConnected) {
      host = document.createElement('div')
      host.setAttribute('data-antd-static-host', '')
      document.body.appendChild(host)
      container[HOST] = host
    }
    return host
  }
  return container
}

export function render(node, container) {
  const target = mountTarget(container)
  const root = container[MARK] || createRoot(target)
  container[MARK] = root
  flushSync(() => {
    root.render(node)
  })
}

export function unmount(container) {
  return Promise.resolve().then(() => {
    container?.[MARK]?.unmount()
    delete container[MARK]
  })
}

export function _r() {}

export function _u() {}
