import { Link } from "react-router";
import { Search } from "lucide-react";
import BrandMark from "./BrandMark";

export default function Header({ onSearch }) {
  return <header className="shell-header">
    <Link to="/" className="postwave-wordmark" aria-label="PostWave overview"><BrandMark /><span>PostWave</span></Link>
    <button type="button" className="shell-search" aria-label="Search pages" onClick={onSearch}><Search size={18} strokeWidth={1.5} aria-hidden="true" /><span>Go to a page</span><kbd>Ctrl K</kbd></button>
  </header>;
}
