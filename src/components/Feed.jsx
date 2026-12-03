import ItemCard from './ItemCard.jsx'

function rank(item, likes, likedTopics) {
  const topicMatch = item.topics.filter((t) => likedTopics.includes(t)).length
  const liked = likes.includes(item.id)
  // liked item + topic matches boost
  return (liked ? 1000 : 0) + topicMatch * 10 + (liked ? 0 : 1)
}

export default function Feed({ items, likes, likedTopics }) {
  const sorted = [...items].sort((a, b) => {
    const ra = rank(a, likes, likedTopics)
    const rb = rank(b, likes, likedTopics)
    if (rb !== ra) return rb - ra
    return new Date(b.date) - new Date(a.date)
  })

  return (
    <div className="feed">
      {sorted.map((item) => (
        <ItemCard key={item.id} item={item} allItems={items} />
      ))}
      {sorted.length === 0 && <p className="empty">No items yet — run the pipeline to add facts.</p>}
    </div>
  )
}
