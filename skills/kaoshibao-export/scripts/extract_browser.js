// Paste into Chromium/Edge DevTools Console on:
//   https://www.kaoshibao.com/online/?paperId=<paperId>...
//
// Wait for console output: KSB_EXPORT_DONE <loaded> / <total> fonts: [...]
// Then run synchronously in Console to copy JSON to clipboard:
//   copy(window.__KSB_DONE__ ? JSON.stringify(window.__KSB_EXPORT__) : 'NOT_READY')
//
// Or download directly as a .json file (manual mode without clipboard):
//   (() => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(window.__KSB_EXPORT__, null, 2)], {type: 'application/json'})); a.download = `ksb_${window.__KSB_EXPORT__.paperId || 'export'}.json`; a.click(); })()

(async () => {
  const walk = (vm, depth = 0) => {
    if (!vm || depth > 12) return null;
    if (vm.$data && Array.isArray(vm.$data.listsIds)) return vm;
    for (const child of (vm.$children || [])) {
      const hit = walk(child, depth + 1);
      if (hit) return hit;
    }
    return null;
  };

  const nuxtRoot = document.querySelector('#__nuxt');
  const vm = nuxtRoot && nuxtRoot.__vue__ ? walk(nuxtRoot.__vue__) : null;
  if (!vm) {
    console.error('KSB_EXPORT_ERROR: Vue practice component not found. Ensure you are on /online/?paperId=...');
    return;
  }

  const ids = vm.$data.listsIds;
  const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  window.__KSB_DONE__ = false;

  // Batched pagination: resetPageInfo() reads vm.topicNum, so update topicNum before each fetch.
  for (let i = 0; i < ids.length; i += 10) {
    if (!vm.$data.questionMap[ids[i]]) {
      vm.topicNum = i;
      try {
        await vm.getQuestionsByIds();
      } catch (err) {
        console.error('Batch fetch error at index', i, err);
      }
      await sleep(300);
    }
  }

  // Fallback pass for any missing individual question IDs.
  for (let i = 0; i < ids.length; i++) {
    if (!vm.$data.questionMap[ids[i]]) {
      vm.topicNum = i;
      try {
        await vm.getQuestionsByIds();
      } catch (err) {
        console.error('Single fetch error at index', i, err);
      }
      await sleep(300);
    }
  }

  // Restore initial question position cleanly.
  vm.topicNum = 0;

  // Export non-VIP fields only (explicitly excludes VIP-gated ai_analysis).
  const items = ids.map((id, idx) => {
    const q = vm.$data.questionMap[id] || {};
    return {
      idx: idx + 1,
      id,
      qtype: q.qtype,
      type_name: q.type_name,
      chapter: q.chapter,
      question: q.question,
      options: q.options,
      answer: q.answer,
      analysis: q.analysis,
      special_font: q.special_font,
      question_images: q.question_images,
      answer_images: q.answer_images,
      ques_imgs: q.ques_imgs,
      ans_img: q.ans_img,
    };
  });

  const fonts = [...new Set(items.map((x) => x.special_font).filter(Boolean))];
  window.__KSB_EXPORT__ = {
    title: vm.$data.paper?.name || document.title,
    paperId: vm.$data.paper?.id || '',
    total: ids.length,
    loaded: items.filter((x) => x.question).length,
    fonts,
    types: vm.$data.types,
    items,
  };
  window.__KSB_DONE__ = true;
  console.log(
    'KSB_EXPORT_DONE',
    window.__KSB_EXPORT__.loaded,
    '/',
    window.__KSB_EXPORT__.total,
    'fonts:',
    fonts
  );
})();
