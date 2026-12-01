import { Globe, MessageCircle, Repeat2, Send, ThumbsUp } from "lucide-react";

export default function PostPreview({ post, images }) {
  return <article className="post-preview" aria-label="LinkedIn-style post preview">
    <div className="profile"><div className="avatar">Y</div><div><strong>Your name</strong><p>Your headline goes here</p><small>Just now · <Globe size={12} aria-hidden="true" /></small></div><span className="preview-label">Preview</span></div>
    <div className={post ? "preview-copy" : "preview-copy placeholder"}>{post || "Your next great conversation starts with an idea.\n\nGenerate a draft to see how your post could look in the feed."}</div>
    {images.length > 0 && <div className="preview-images">{images.map(image => <img key={image.id} src={image.src} alt={image.name} />)}</div>}
    <div className="social-actions" aria-hidden="true">{[[ThumbsUp,"Like"],[MessageCircle,"Comment"],[Repeat2,"Repost"],[Send,"Send"]].map(([Icon,label]) => <span key={label}><Icon size={16} />{label}</span>)}</div>
  </article>;
}
