import { saveLikes, isLiked } from '../lib/store.js'

export default function ItemCard({ item, allItems }) {
  const liked = isLiked(item.id)
  const handleLike = () => saveLikes(item.id, allItems)

  return (
    <article className={`card ${liked ? 'card-liked' : ''}`}>
      {item.image_url && (
        <img
          className="card-image"
          src={item.image_url}
          alt={item.text || ''}
          loading="lazy"
          onError={(e) => { e.target.style.display = 'none' }}
        />
      )}
      <div className="card-body">
        <span className="card-type">{item.type}</span>
        <p className="card-text">{item.text}</p>
        <div className="card-topics">
          {item.topics.map((t) => (
            <span key={t} className="topic-tag">#{t}</span>
          ))}
        </div>
        <div className="card-footer">
          {item.source_url ? (
            <a className="card-source" href={item.source_url} target="_blank" rel="noopener noreferrer">
              source
            </a>
          ) : <span />}
          <button
            className={`like-btn ${liked ? 'like-btn-active' : ''}`}
            onClick={handleLike}
            aria-label={liked ? 'Unlike' : 'Like'}
          >
            {liked ? '♥' : '♡'}
          </button>
        </div>
      </div>
    </article>
  )
}
