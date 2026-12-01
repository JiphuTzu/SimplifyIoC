# Prefab YAML 基础模板（uGUI）

用于**直接编辑 `.prefab` 文件**落地 UI，无需打开 Unity 编辑器、也无需去本机安装目录或 `Library/PackageCache` 找组件模板。

优先使用 `scripts/prefab_yaml.py`（已生成并验证过完整字段）；只有需要手工微调少量 YAML 时，才参考下面的裸模板。

## 1. 固定 GUID

`com.unity.ugui@1.0.0` 中这些脚本的 GUID 在所有 Unity 工程一致，可直接写入：

| 组件 | GUID |
| --- | --- |
| Image | `fe87c0e1cc204ed48ad3b37840f39efc` |
| Text | `5f7201a12d95ffc409449d95f23cf332` |
| Button | `4e29b1a8efbd4b44bb3f3716e73f07ff` |
| InputField | `d199490a83bb2b844b9695cbf13b01ef` |
| ScrollRect | `1aa08ab6e0800fa44ae55d278d1423e3` |
| Mask | `31a19414c41e5ae4aae2af33fee712f6` |
| RectMask2D | `3312d7739989d2b4e91e6319e9a96d76` |
| VerticalLayoutGroup | `59f8146938fff824cb5fd77236b75775` |
| HorizontalLayoutGroup | `30649d3a9faa99c48a7b1166b86bf2a0` |
| GridLayoutGroup | `8a8695521f0d02e499659fee002a26c2` |
| ContentSizeFitter | `3245ec927659c4140ac4f8d17403cc18` |
| CanvasScaler | `0cd44c1031e13a943bb63640046fad76` |
| GraphicRaycaster | `dc42784cf147c0c48a680349fa168899` |
| Toggle | `9085046f02f69544eb97fd06b6048fe2` |
| Slider | `67db9e8f0e2ae9c40bc1e2b64352a6b4` |
| Scrollbar | `2a4db7a114972834c8e4117be1d82ba3` |
| Dropdown | `0d0b652f32a2cc243917e4028fa0f046` |
| Shadow | `cfabb0440166ab443bba8876756fdfa9` |
| Outline | `e19747de3f5aca642ab2be37e372fb86` |

### TextMeshPro（TMP）

TMP 的脚本 GUID（`com.unity.textmeshpro` 3.x）：

| 组件 | GUID |
| --- | --- |
| TextMeshProUGUI | `f4688fdb7df04437aeb418b961361dc5` |
| TMP_Text | `5143f58107604835ab1a5efa2d8818fd` |
| TMP_InputField | `2da0c512f12947e489f739169773d7ca` |
| TMP_Dropdown | `7b743370ac3e4ec2a1668f5455a8ef8a` |
| TMP_Settings | `2705215ac5b84b70bacc50632be6e391` |

TMP **没有独立 Button**：按钮仍用 uGUI `Button`，只是文本子节点换成 `TextMeshProUGUI`。

内置字体引用（uGUI Text）：`{fileID: 12800000, guid: 0000000000000000e000000000000000, type: 0}`。若工程使用自定义字体，从现有 Text 组件复制 `m_Font` 整行。TMP 字体资源由 `find_tmp_font_ref()` 自动探测 `Assets/TextMesh Pro/Resources/Fonts & Materials/`，优先 `LiberationSans SDF.asset`。

### 文本后端自动检查

`detect_text_backend()` 按以下顺序判定，命中任一即返回 `tmp`，否则 `ugui`：

1. `Packages/manifest.json` 含 `com.unity.textmeshpro`
2. `Packages/packages-lock.json` 含 `com.unity.textmeshpro`
3. `Library/PackageCache/com.unity.textmeshpro@*` 存在
4. `Assets/TextMesh Pro` 目录存在

`PrefabBuilder` 默认自动探测；也可显式传 `text_backend='ugui'` 强制回退到普通 uGUI。

## 2. 用脚本生成（推荐）

```python
import sys
sys.path.insert(0, '<skill>/scripts')
import prefab_yaml as py

b = py.PrefabBuilder('Assets/Prefabs/MyPanel.prefab')  # 自动探测 TMP / uGUI
# 如工程引入了 TMP 但本次要生成普通 uGUI：PrefabBuilder(path, text_backend='ugui')
print(b.text_backend, b.tmp_font_ref)
root_rt = b.rt_of(b.find_go('Root'))

# 新面板：GameObject + RectTransform + CanvasRenderer + Image
go, rt, _ = b.game_object('EditPanel', root_rt, (0, 0, 1, 1), (0, 0), (0, 0))
b.image(go, (0.06, 0.07, 0.10, 0.96))
b.add_child(root_rt, rt)

# 组合控件：自带 Text 子节点、Image、Button/InputField 及其引用
b.make_button(rt, 'SaveButton', 0, -40, '保存')
b.make_input(rt, 'NameInput', -80, '名称')

# 自定义脚本字段：fields 为两格缩进的序列化字段行
b.mono(go, '<脚本 guid>', '  _target: {fileID: 0}\n')

if b.verify():
    raise RuntimeError('存在悬空 fileID 引用')
b.save()
```

关键 API：

- `find_go(name)` / `rt_of(go)` / `child_map(go)`：定位现有层级。
- `game_object(...)`：返回 `(go_id, rt_id, canvas_renderer_id)`；`make_go` 是别名。
- `image / text / button / input_field / mono`：追加组件并自动接 `m_GameObject`、`m_TargetGraphic`、`m_TextComponent`、`m_Placeholder`。
- `add_child(parent_rt, child_rt)`：同时写入子节点的 `m_Father` 与父节点的 `m_Children`。
- `verify()`：返回所有指向不存在文档的 fileID；`save()` 会在有悬空引用时拒绝写盘。
- 新 fileID 从 `900000` 起自动跳过已占用值，避免与现有对象冲突。

## 3. 裸模板（手工微调时复制）

占位符：`{{GO}}` / `{{RT}}` / `{{COMP}}` 为对应 fileID；变量名按上下文替换。

### GameObject + RectTransform + CanvasRenderer

```yaml
--- !u!1 &{{GO}}
GameObject:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {fileID: 0}
  m_PrefabInstance: {fileID: 0}
  m_PrefabAsset: {fileID: 0}
  serializedVersion: 6
  m_Component:
  - component: {fileID: {{RT}}}
  - component: {fileID: {{CR}}}
  m_Layer: 5
  m_Name: {{NAME}}
  m_TagString: Untagged
  m_Icon: {fileID: 0}
  m_NavMeshLayer: 0
  m_StaticEditorFlags: 0
  m_IsActive: 1
--- !u!224 &{{RT}}
RectTransform:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {fileID: 0}
  m_PrefabInstance: {fileID: 0}
  m_PrefabAsset: {fileID: 0}
  m_GameObject: {fileID: {{GO}}}
  m_LocalRotation: {x: 0, y: 0, z: 0, w: 1}
  m_LocalPosition: {x: 0, y: 0, z: 0}
  m_LocalScale: {x: 1, y: 1, z: 1}
  m_ConstrainProportionsScale: 0
  m_Children:
  m_Father: {fileID: {{PARENT_RT}}}
  m_LocalEulerAnglesHint: {x: 0, y: 0, z: 0}
  m_AnchorMin: {x: {{AMIN_X}}, y: {{AMIN_Y}}}
  m_AnchorMax: {x: {{AMAX_X}}, y: {{AMAX_Y}}}
  m_AnchoredPosition: {x: {{POS_X}}, y: {{POS_Y}}}
  m_SizeDelta: {x: {{SIZE_X}}, y: {{SIZE_Y}}}
  m_Pivot: {x: 0.5, y: 0.5}
--- !u!222 &{{CR}}
CanvasRenderer:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {fileID: 0}
  m_PrefabInstance: {fileID: 0}
  m_PrefabAsset: {fileID: 0}
  m_GameObject: {fileID: {{GO}}}
  m_CullTransparentMesh: 1
```

### Image / Text / Button / InputField

MonoBehaviour 公共头（后面接各自字段）：

```yaml
--- !u!114 &{{COMP}}
MonoBehaviour:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {fileID: 0}
  m_PrefabInstance: {fileID: 0}
  m_PrefabAsset: {fileID: 0}
  m_GameObject: {fileID: {{GO}}}
  m_Enabled: 1
  m_EditorHideFlags: 0
  m_Script: {fileID: 11500000, guid: {{GUID}}, type: 3}
  m_Name: 
  m_EditorClassIdentifier:
```

- **Image**（GUID 见上表）：`m_Material: {fileID: 0}`、`m_Color: {r: 1, g: 1, b: 1, a: 1}`、`m_RaycastTarget: 1`、`m_RaycastPadding: {x: 0, y: 0, z: 0, w: 0}`、`m_Maskable: 1`、`m_OnCullStateChanged: m_PersistentCalls: m_Calls: []`、`m_Sprite: {fileID: 0}`、`m_Type: 0`、`m_PreserveAspect: 0`、`m_FillCenter: 1`、`m_FillMethod: 4`、`m_FillAmount: 1`、`m_FillClockwise: 1`、`m_FillOrigin: 0`、`m_UseSpriteMesh: 0`、`m_PixelsPerUnitMultiplier: 1`。
- **Text**：`m_FontData` 下依次 `m_Font`、`m_FontSize`、`m_FontStyle: 0`、`m_BestFit: 0`、`m_MinSize: 1`、`m_MaxSize: 100`、`m_Alignment: 3`、`m_AlignByGeometry: 0`、`m_RichText: 1`、`m_HorizontalOverflow: 0`、`m_VerticalOverflow: 1`、`m_LineSpacing: 1`；最后 `m_Text: "..."`。中文/特殊字符注意转义反斜杠与引号。
- **Button / InputField**：两者都先写 Selectable 公共字段（`m_Navigation`、`m_Transition: 1`、`m_Colors`、`m_SpriteState`、`m_AnimationTriggers`、`m_Interactable: 1`、`m_TargetGraphic: {fileID: {{IMAGE_COMP}}}`）。Button 再接 `m_OnClick`；InputField 再接 `m_TextComponent`、`m_Placeholder`、`m_ContentType: 0`、`m_InputType: 0`、`m_LineType: 0`、`m_CaretColor`、`m_SelectionColor`、`m_Text:`、`m_CaretBlinkRate: 0.85`、`m_CaretWidth: 1`、`m_ReadOnly: 0`、`m_ShouldActivateOnSelect: 1`。
- InputField 必须有两个 Text 子对象：`Text`（`m_TextComponent`，初始空）和 `Placeholder`（`m_Placeholder`，显示提示文字）。完整字段以 `scripts/prefab_yaml.py` 的模板为准。

### TMP 组件要点

- `text()` 会按 `text_backend` 自动改用 `TextMeshProUGUI`；`make_button()` 的文本子节点随之变成 TMP 文本，Button 组件本身不变。
- `make_input()` 在 TMP 模式下会多建一层 `Text Area`（带 `RectMask2D`），其下挂 `Text` 与 `Placeholder` 两个 TMP 文本；`TMP_InputField.m_TextViewport` 指向该 `Text Area` 的 RectTransform。
- `tmp_text()` 自动填入探测到的 `m_fontAsset` 与 `m_sharedMaterial`（默认材质 internalID `2180264`）；若工程中材质 ID 不同，可显式传 `shared_material_ref`。
- TMP 文本字段是 `m_text`（小写），没有 uGUI 的 `m_FontData` / `m_Alignment`；对齐走 `m_HorizontalAlignment` / `m_VerticalAlignment`。
- 未引入 TMP 时不要手写 TMP 组件；保持 `text_backend='ugui'`，用内置 Arial 字体。

## 4. 校验清单

- [ ] 每个 `{fileID: n}`（n≠0）都能在文档中找到对应 `--- !u!… &n`。
- [ ] 父子双向一致：子节点 `m_Father` 指向父 RectTransform，父节点 `m_Children` 包含子节点。
- [ ] `[Child("path")]` 引用的对象名与代码中的路径字符串完全一致；用 `[Child(true)]` 时对象名（忽略大小写）需与字段名去掉前导下划线后一致；`[Child]` 无参要求组件挂在 UI 根物体自身。
- [ ] 没有改动既有对象的 `anchorMin/Max`、`sizeDelta`、`offsetMin/Max`；调整前先向用户确认。
- [ ] 生成后用 `PrefabBuilder.verify()` 或等价脚本检查悬空引用，再写盘。
- [ ] 文本后端与工程一致：引入 TMP 时用 TMP 模板并填入工程 TMP 字体；未引入时不写 TMP 组件，回退 uGUI。
