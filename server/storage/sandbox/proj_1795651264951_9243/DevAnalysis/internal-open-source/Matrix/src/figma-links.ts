export interface FigmaWorkItem {
  id: number;
  title: string;
  url: string | null;
  description_html: string | null;
}

export interface FigmaLink {
  url: string;
  work_item_ids: number[];
  work_item_titles: string[];
  work_item_urls: string[];
  occurrence_count: number;
}

export function extractFigmaLinks(items: FigmaWorkItem[]): FigmaLink[] {
  const links = new Map<string, { url: string; work_items: Map<number, { title: string; url: string }>; occurrence_count: number }>();
  for (const item of items) {
    const description = (item.description_html ?? '').replace(/&amp;/gi, '&');
    for (const rawUrl of description.match(/https?:\/\/[^\s"'<>]+/gi) ?? []) {
      const url = rawUrl.replace(/[),.;]+$/, '');
      let hostname: string;
      try { hostname = new URL(url).hostname; } catch { continue; }
      if (!/(^|\.)figma\.com$/i.test(hostname)) continue;
      const entry = links.get(url) ?? { url, work_items: new Map<number, { title: string; url: string }>(), occurrence_count: 0 };
      entry.work_items.set(item.id, { title: item.title, url: item.url ?? '' });
      entry.occurrence_count += 1;
      links.set(url, entry);
    }
  }
  return [...links.values()].map((entry) => {
    const workItems = [...entry.work_items.entries()];
    return {
      url: entry.url,
      work_item_ids: workItems.map(([id]) => id),
      work_item_titles: workItems.map(([, item]) => item.title),
      work_item_urls: workItems.map(([, item]) => item.url),
      occurrence_count: entry.occurrence_count,
    };
  }).sort((left, right) => left.url.localeCompare(right.url));
}
