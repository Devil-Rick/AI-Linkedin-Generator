import { useState } from "react";

// One in-memory owner for values needed by both Overview and the mounted Studio.
export default function useStudioSession() {
  const [idea, setIdea] = useState("");
  const [style, setStyle] = useState("Practical");
  const [audience, setAudience] = useState("Founders and small teams");
  const [post, setPost] = useState("");
  const [comparison, setComparison] = useState(null);
  const [currentReview, setCurrentReview] = useState(null);
  const [images, setImages] = useState([]);
  const [busy, setBusy] = useState(false);
  return { idea, setIdea, style, setStyle, audience, setAudience, post, setPost,
    comparison, setComparison, currentReview, setCurrentReview, images, setImages, busy, setBusy };
}
