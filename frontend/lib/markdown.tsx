import type { Components } from "react-markdown";

/** An image in agent or scraped markdown is shown as its alt text: an <img> loads with no click and can carry data out in its URL. */
export const noImages: Components = {
  img: ({ alt }) => (alt ? <span>{alt}</span> : null),
};
