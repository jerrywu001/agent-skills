# 可复用的 Three.js 镜头与材质

优先复用目标工程已有模块，不要覆盖本地改动。缺失时从本 Skill 的 `assets/three/` 复制需要的 `.ts` 源文件到工作区。基准是 Three.js 0.188、TypeScript、WebGL2；不是独立播放器。模块引用 `three`，`film-lens.ts` 还引用同目录 `film-studio.ts`。已有手写浏览器模块映射（如 `scripts/watch-art.mjs`）时须同步补齐导入。

|需要|入口|使用原则|
|---|---|---|
|双剪版时钟|`film-cut.ts`：`targets`、`validatePlan`、`validateCut`、`timeInCut`、`modelTime`、`cutLine`|竖约 75 秒、横约 150 秒。用相同章节内进度切换，分别传入实际片长、镜轨与分句。只给机构传模型时间。|
|材质和重复件|`film-craft.ts`：`metal(color,roughness,metalness)`、`enamel(color,roughness)`、`relief(kind,repeatX,repeatY)`、`bank(parent,geo,material,count,pose)`|同场景共享材质。铝合金粗糙度约 .26，喷涂外壳用清漆而非裸金属。`oak/linen/stone` 纹理作 bumpMap，先从 `.003` 量级试；重复散热片、格栅用实例化。必须有 UV。|
|棚灯与反射|`film-studio.ts`：`filmStudio(renderer,scene,model.root,quality,compact)`|每个渲染器只建一次；会把模型加进场景。室外夕阳、室内百叶投影等由各集补充；不要每帧建环境贴图。|
|运镜与动效|`film-motion.ts`：`trackAt(keys,t,distanceIndex)`、`envelope(t,a,b,c,d)`、`leader(ctx,label,px,py,vertical,alpha,age,color,font)`|轨迹第一列为秒，距离列必须正数；平移连续过点、反向时减速、间隔小于 .05 秒视为切镜。水平、竖直镜轨分别写，不能靠裁切。`age` 是标注出现后秒数。锚点用实际部件世界坐标投影到成片像素。|
|镜头后处理|`film-lens.ts`：`filmLens(renderer,quality,false)`|第三参默认 false；true 开启强化景深，焦点由调用方提供，`render` 第五参可传外景权重 0–1。预览轻量；导出增强阴影、拉丝反射、接触暗部、景深与相机运动拖影。不是逐件运动模糊或流体解算。|

```ts
// 在各自的预览或导出实例初始化，不在 draw 内分配渲染器。
const studio = filmStudio(renderer, scene, model.root, quality, compact);
let lens = filmLens(renderer, quality, false);
function draw(t:number) {
  if (quality === 'export' && lens) {
    cameraAt(Math.max(0, t - .4 / 60)); // 用轨迹求快门前的位置，不读上一帧
    lens.setShutter(camera);
  }
  cameraAt(t);  // 同时更新构图焦点 aim（世界坐标）
  poseAt(t); studio.update(t);
  if (lens && !lens.render(scene,camera,t,aim)) { lens.dispose(); lens = null; }
  if (!lens) renderer.render(scene,camera);
  // 再把 renderer.domElement 画到 2D 合成画布，最后加标注和字幕。
}
// 销毁时 lens?.dispose(); studio.dispose(); 再释放自己的几何、材质、纹理、renderer。
```

- `quality` 为 `'preview'` 或 `'export'`。试导和全片用相同 `'export'`；不支持浮点附件时回退基础绘制，不能黑屏。预览和导出同机位、同姿态、同时码。另对独立目标调用 `setFormat` 后重设尺寸和投影矩阵。不要在后处理里模糊字幕。
- 先看远景轮廓和接触阴影，再看真实作用点。用结构细节而非堆高亮表现装配：面板压边、密封套、螺栓、轮轴和实际连接的管线。远景建筑有不同深度，窗帘、叶片等随环境轻微响应。环境不能与解说争焦点。
- 微距前画出机构实物接触顺序。机位不能穿进装配件；遮挡核心接点时，先沿真实拆装方向移走覆盖层或做局部剖切，回到全景前复原。标记跟随齿位、阀片或活塞的世界坐标，不能钉死在屏幕上。给接触面保留材质对比和足够景深。慢动作的锁止、释放与再锁止用同一机构状态驱动模型、引线、状态条和拟音。沿各剪辑的 `modelTime` 采样过点，慢放、停留和逆向经过分别处理；不沿用旧片时刻表。图解宽度应实测中英标签后累加留白。
- 一次讲一个因果。相变用同一高度函数驱动液面、气泡与液滴，热量箭头只沿传热方向移动；气流和冷媒分别沿各自的路径。颜色表示相对变化，不虚构压强、热量比例。说明微观画面是放大示意。
- 每次试投前只抽关键帧，重点看切镜前后、剖面接缝、口播指向、前景虚化、文字安全区和回拖一致性。用同一时刻比较预览和高画质；发现差异先区分构图问题和后处理问题。具体审片与交付关卡见 `production.md`。
