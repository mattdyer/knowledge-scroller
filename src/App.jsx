import { useEffect, useState } from 'react'
import items from './data/items.json'
import Feed from './components/Feed.jsx'
import { loadLikes, loadLikedTopics } from './lib/store.js'

export default function App() {
  const [likes, setLikes] = useState(loadLikes())
  const [topics, setTopics] = useState(loadLikedTopics())

  useEffect(() => {
    const sync = () => {
      setLikes(loadLikes())
      setTopics(loadLikedTopics())
    }
    sync()
    window.addEventListener('ks:likes-changed', sync)
    return () => window.removeEventListener('ks:likes-changed', sync)
  }, [])

  return (
    <div className="app">
      <header className="app-header">
        <h1>Knowledge Scroller</h1>
        <p className="tagline">
          {items.length} items &middot; {likes.length} liked
          {topics.length > 0 && <> &middot; topics: {topics.slice(0, 5).join(', ')}{topics.length > 5 ? '…' : ''}</>}
        </p>
      </header>
      <main>
        <Feed
          items={items}
          likes={likes}
          likedTopics={topics}
          onToggleLike={(id) => {
            setLikes(loadLikes())
            setTopics(loadLikedTopics())
          }}
        />
      </main>
      <footer className="app-footer">
        <p>Facts sourced from Wikipedia &amp; the web &middot; images via Wikimedia Commons</p>
      </footer>
    </div>
  )
}
