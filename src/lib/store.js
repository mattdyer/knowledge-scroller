const LIKES_KEY = 'ks_likes'
const TOPICS_KEY = 'ks_liked_topics'

export function loadLikes() {
  try {
    return JSON.parse(localStorage.getItem(LIKES_KEY) || '[]')
  } catch {
    return []
  }
}

export function loadLikedTopics() {
  try {
    return JSON.parse(localStorage.getItem(TOPICS_KEY) || '[]')
  } catch {
    return []
  }
}

export function saveLikes(id, items) {
  const likes = loadLikes()
  const set = new Set(likes)
  if (set.has(id)) set.delete(id)
  else set.add(id)
  const arr = [...set]
  localStorage.setItem(LIKES_KEY, JSON.stringify(arr))
  // recompute topics from liked items
  const topics = new Set()
  for (const itemId of arr) {
    const item = items.find((i) => i.id === itemId)
    if (item) item.topics.forEach((t) => topics.add(t))
  }
  localStorage.setItem(TOPICS_KEY, JSON.stringify([...topics]))
  window.dispatchEvent(new CustomEvent('ks:likes-changed'))
  return arr
}

export function isLiked(id) {
  return loadLikes().includes(id)
}
