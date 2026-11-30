/* 总览灯覆盖：按锁态核账，漂移时见红，禁叠绿 */
window.BG_PAINT_03 = {
  title: '赎回漏检挑战锁',
  apply(summary) {
    if (!summary) return summary;
    const chip = summary.paint_chip || {};
    summary.paint_title = this.title;
    summary.paint_chip = {
      chip: chip.chip || (chip.aligned === false ? '账实漂移' : '口径已齐'),
      aligned: chip.aligned !== false,
      drift: chip.drift || 0,
    };
    return summary;
  },
};
