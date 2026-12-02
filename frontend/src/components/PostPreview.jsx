import { Globe, MessageCircle, Repeat2, Send, ThumbsUp } from "lucide-react";
import Card from "./ui/Card";
import EmptyState from "./ui/EmptyState";
import Skeleton from "./ui/Skeleton";

export default function PostPreview({ post, images, busy = false }) {
  return <Card as="article" className="post-preview" aria-label="LinkedIn-style post preview">
    <div className="profile"><div className="avatar">Y</div><div><strong>Your name</strong><p>Your headline goes here</p><small>Just now · <Globe size={12} aria-hidden="true" /></small></div><span className="preview-label">Preview</span></div>
    {post ? <div className="preview-copy">{post}</div> : busy
      ? <Skeleton className="preview-loading" label="Preparing your draft preview" />
      : <EmptyState className="preview-empty" title="Your perspective belongs here">Start with a lesson, a project or an idea. Your draft will appear here for you to shape.</EmptyState>}
    {images.length > 0 && <div className="preview-images">{images.map(image => <img key={image.id} src={image.src} alt={image.name} />)}</div>}
    <div className="social-actions" aria-hidden="true">{[[ThumbsUp,"Like"],[MessageCircle,"Comment"],[Repeat2,"Repost"],[Send,"Send"]].map(([Icon,label]) => <span key={label}><Icon size={16} />{label}</span>)}</div>
  </Card>;
}
