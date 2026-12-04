/**
 * 动作脚本模板 —— 复制成自己的 actions.mjs，用 --script 传进去。
 *
 *   node "$SKILL_DIR/scripts/capture.mjs" \
 *     --serve ./dist --out out/demo.mp4 --script ./actions.mjs
 *
 * 契约
 *   导出 default async (page, ctx) => {}
 *   page  Page（playwright）
 *   ctx   { VW, VH, sleep(ms), mark(name), log(...), page }
 *
 * 三条硬规矩
 *   1. 只用 page.mouse.* / page.keyboard.* / page.locator 的正常操作，
 *      它们发的是可信输入事件，光标注入层和页面业务代码都收得到。
 *   2. 每个「值得单独剪出来」的时刻都打一个 mark，后期按时间码裁，
 *      不要指望录制中分段。
 *   3. 末帧要留 0.8s 静止，否则转场时画面还在动，剪辑会很难受。
 */

export default async function actions(page, ctx) {
  const { sleep, mark, log } = ctx;

  // ---- 开头：等一个「画面稳定」的信号，别把骨架屏录进去
  // 换成你自己的断言：等列表出现、等 loading 消失、等图表画完……
  await page.waitForSelector("main, #app, #root", { state: "visible" });
  await sleep(600);

  // ---- 场景 1：展示首屏
  mark("scene1:hero");
  await page.mouse.move(ctx.VW * 0.5, ctx.VH * 0.55, { steps: 12 });
  await sleep(1200);

  // ---- 场景 2：点击一个真实可交互元素
  // 用坐标点比 locator.click() 好看：观众能看到光标「移过去再按下」
  const btn = page.locator("button").first();
  if (await btn.count()) {
    const box = await btn.boundingBox();
    if (box) {
      await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 18 });
      await sleep(220);
      await page.mouse.down();
      await sleep(90);
      await page.mouse.up();
      log("已点击首个按钮");
    }
  }
  await sleep(1400);

  // ---- 场景 3：滚动展示长页面
  mark("scene3:scroll");
  for (let i = 0; i < 4; i++) {
    await page.mouse.wheel(0, 380);
    await sleep(420);
  }
  await sleep(900);

  // ---- 结尾：回到顶部，留静止尾帧
  await page.evaluate(() => window.scrollTo({ top: 0, behavior: "smooth" }));
  await sleep(1000);
  mark("end");
}
