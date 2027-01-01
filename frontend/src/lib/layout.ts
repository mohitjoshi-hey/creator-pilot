export const NARROW_SCREEN_MAX_WIDTH = 767

export function shouldStartConversationCollapsed(viewportWidth: number): boolean {
  return viewportWidth <= NARROW_SCREEN_MAX_WIDTH
}

export function conversationDockPadding(dockHeight: number): number {
  return Math.max(dockHeight + 24, 96)
}
