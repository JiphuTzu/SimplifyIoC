"""Unity prefab YAML 生成工具（uGUI 常用组件）。

用途：在不打开 Unity 编辑器、不查 PackageCache 的情况下，直接给 .prefab
文件追加 GameObject / RectTransform / Image / Text / Button / InputField 等
组件，并自动接好父子层级与 fileID 引用。

典型用法：

    import prefab_yaml as py
    b = py.PrefabBuilder('Assets/Prefabs/MyPanel.prefab')
    root_rt = b.rt_of(b.find_go('Root'))
    panel_go, panel_rt, _ = b.make_go('EditPanel', root_rt, (0, 0, 1, 1), (0, 0), (0, 0))
    b.image(panel_go, (0.06, 0.07, 0.10, 0.96))
    b.add_child(root_rt, panel_rt)
    b.make_button(panel_rt, 'SaveButton', 0, -40, '保存')
    missing = b.verify()
    if missing:
        raise RuntimeError('dangling fileID: %s' % missing)
    b.save()

注意：
- 只用 UTF-8 + LF 写出；Unity 可正常读取。
- 新 fileID 默认从 900000 起，会自动跳过已占用 ID。
- 本模块不修改已有对象的布局（anchor / size / position），只添加新对象或在
  新对象内部设置布局；如需调整既有布局，先向用户确认。
"""

import os
import re

# com.unity.ugui 1.0.0 中这些脚本的 GUID 在所有 Unity 工程里一致。
UI_GUID = {
    'Image': 'fe87c0e1cc204ed48ad3b37840f39efc',
    'Text': '5f7201a12d95ffc409449d95f23cf332',
    'Button': '4e29b1a8efbd4b44bb3f3716e73f07ff',
    'InputField': 'd199490a83bb2b844b9695cbf13b01ef',
    'ScrollRect': '1aa08ab6e0800fa44ae55d278d1423e3',
    'Mask': '31a19414c41e5ae4aae2af33fee712f6',
    'RectMask2D': '3312d7739989d2b4e91e6319e9a96d76',
    'VerticalLayoutGroup': '59f8146938fff824cb5fd77236b75775',
    'HorizontalLayoutGroup': '30649d3a9faa99c48a7b1166b86bf2a0',
    'GridLayoutGroup': '8a8695521f0d02e499659fee002a26c2',
    'ContentSizeFitter': '3245ec927659c4140ac4f8d17403cc18',
    'CanvasScaler': '0cd44c1031e13a943bb63640046fad76',
    'GraphicRaycaster': 'dc42784cf147c0c48a680349fa168899',
    'Toggle': '9085046f02f69544eb97fd06b6048fe2',
    'Slider': '67db9e8f0e2ae9c40bc1e2b64352a6b4',
    'Scrollbar': '2a4db7a114972834c8e4117be1d82ba3',
    'Dropdown': '0d0b652f32a2cc243917e4028fa0f046',
    'Shadow': 'cfabb0440166ab443bba8876756fdfa9',
    'Outline': 'e19747de3f5aca642ab2be37e372fb86',
}
# com.unity.textmeshpro 3.x 的脚本 GUID。TMP 没有独立 Button，按钮仍用
# uGUI Button，只是文本子节点换成 TextMeshProUGUI。
TMP_GUID = {
    'TextMeshProUGUI': 'f4688fdb7df04437aeb418b961361dc5',
    'TMP_Text': '5143f58107604835ab1a5efa2d8818fd',
    'TMP_InputField': '2da0c512f12947e489f739169773d7ca',
    'TMP_Dropdown': '7b743370ac3e4ec2a1668f5455a8ef8a',
    'TMP_Settings': '2705215ac5b84b70bacc50632be6e391',
}
BUILTIN_FONT = '{fileID: 12800000, guid: 0000000000000000e000000000000000, type: 0}'
TMP_DEFAULT_MATERIAL_ID = '2180264'  # TMP 字体资源内默认材质的常见 internalID
DOC_SEP = re.compile(r'\n--- !u!(\d+) &(\d+)\n')


def find_project_root(start=None):
    """向上查找含 Packages/manifest.json 的 Unity 工程根目录。"""
    path = os.path.abspath(start or os.getcwd())
    while True:
        if os.path.isfile(os.path.join(path, 'Packages', 'manifest.json')):
            return path
        parent = os.path.dirname(path)
        if parent == path:
            return None
        path = parent


def detect_text_backend(project_root=None):
    """返回 'tmp' 或 'ugui'。未显式指定时按工程实际引入情况探测。

    判定顺序：Packages/manifest.json → packages-lock.json → PackageCache 目录
    → Assets 下已有的 TMP 资源。任一命中即认为引入 TMP。
    """
    root = project_root or find_project_root()
    if not root:
        return 'ugui'
    manifest = os.path.join(root, 'Packages', 'manifest.json')
    if os.path.isfile(manifest):
        try:
            if 'com.unity.textmeshpro' in open(manifest, encoding='utf-8').read():
                return 'tmp'
        except OSError:
            pass
    lock = os.path.join(root, 'Packages', 'packages-lock.json')
    if os.path.isfile(lock):
        try:
            if 'com.unity.textmeshpro' in open(lock, encoding='utf-8').read():
                return 'tmp'
        except OSError:
            pass
    cache = os.path.join(root, 'Library', 'PackageCache')
    if os.path.isdir(cache):
        for name in os.listdir(cache):
            if name.startswith('com.unity.textmeshpro@'):
                return 'tmp'
    tmp_assets = os.path.join(root, 'Assets', 'TextMesh Pro')
    if os.path.isdir(tmp_assets):
        return 'tmp'
    return 'ugui'


def find_tmp_font_ref(project_root=None):
    """返回 TMP 默认字体资源引用；找不到时返回 fileID 0 的引用。"""
    root = project_root or find_project_root()
    if not root:
        return '{fileID: 0}'
    font_dir = os.path.join(root, 'Assets', 'TextMesh Pro', 'Resources', 'Fonts & Materials')
    if not os.path.isdir(font_dir):
        return '{fileID: 0}'
    metas = [f for f in os.listdir(font_dir) if f.endswith('.asset.meta')]
    preferred = next((f for f in metas if f == 'LiberationSans SDF.asset.meta'), None)
    target = os.path.join(font_dir, preferred or (metas[0] if metas else ''))
    if not target or not os.path.isfile(target):
        return '{fileID: 0}'
    m = re.search(r'^guid: (\w+)', open(target, encoding='utf-8').read(), re.M)
    if not m:
        return '{fileID: 0}'
    return '{fileID: 11400000, guid: %s, type: 2}' % m.group(1)


def _n(value):
    return str(value)


def _escape(text):
    return (str(text).replace('\\', '\\\\').replace('"', '\\"')
            .replace('\r', '').replace('\n', '\\n'))


SELECTABLE = '''  m_Navigation:
    m_Mode: 3
    m_WrapAround: 0
    m_SelectOnUp: {{fileID: 0}}
    m_SelectOnDown: {{fileID: 0}}
    m_SelectOnLeft: {{fileID: 0}}
    m_SelectOnRight: {{fileID: 0}}
  m_Transition: 1
  m_Colors:
    m_NormalColor: {{r: 1, g: 1, b: 1, a: 1}}
    m_HighlightedColor: {{r: 0.9607843, g: 0.9607843, b: 0.9607843, a: 1}}
    m_PressedColor: {{r: 0.78431374, g: 0.78431374, b: 0.78431374, a: 1}}
    m_SelectedColor: {{r: 0.9607843, g: 0.9607843, b: 0.9607843, a: 1}}
    m_DisabledColor: {{r: 0.78431374, g: 0.78431374, b: 0.78431374, a: 0.5019608}}
    m_ColorMultiplier: 1
    m_FadeDuration: 0.08
  m_SpriteState:
    m_HighlightedSprite: {{fileID: 0}}
    m_PressedSprite: {{fileID: 0}}
    m_SelectedSprite: {{fileID: 0}}
    m_DisabledSprite: {{fileID: 0}}
  m_AnimationTriggers:
    m_NormalTrigger: Normal
    m_HighlightedTrigger: Highlighted
    m_PressedTrigger: Pressed
    m_SelectedTrigger: Selected
    m_DisabledTrigger: Disabled
  m_Interactable: 1
  m_TargetGraphic: {{fileID: {target}}}
'''

TMP_TEXT = '''MonoBehaviour:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {fileID: 0}
  m_PrefabInstance: {fileID: 0}
  m_PrefabAsset: {fileID: 0}
  m_GameObject: {fileID: %(go)s}
  m_Enabled: 1
  m_EditorHideFlags: 0
  m_Script: {fileID: 11500000, guid: %(guid)s, type: 3}
  m_Name: 
  m_EditorClassIdentifier: 
  m_Material: {fileID: 0}
  m_Color: {r: %(r)s, g: %(g)s, b: %(b)s, a: %(a)s}
  m_RaycastTarget: %(raycast)s
  m_RaycastPadding: {x: 0, y: 0, z: 0, w: 0}
  m_Maskable: 1
  m_OnCullStateChanged:
    m_PersistentCalls:
      m_Calls: []
  m_text: "%(text)s"
  m_isRightToLeft: 0
  m_fontAsset: %(font)s
  m_sharedMaterial: %(shared)s
  m_fontSharedMaterials: []
  m_fontMaterial: {fileID: 0}
  m_fontMaterials: []
  m_fontColor32:
    serializedVersion: 2
    rgba: 4294967295
  m_fontColor: {r: %(r)s, g: %(g)s, b: %(b)s, a: %(a)s}
  m_enableVertexGradient: 0
  m_colorMode: 3
  m_fontColorGradient:
    topLeft: {r: 1, g: 1, b: 1, a: 1}
    topRight: {r: 1, g: 1, b: 1, a: 1}
    bottomLeft: {r: 1, g: 1, b: 1, a: 1}
    bottomRight: {r: 1, g: 1, b: 1, a: 1}
  m_fontColorGradientPreset: {fileID: 0}
  m_spriteAsset: {fileID: 0}
  m_tintAllSprites: 0
  m_StyleSheet: {fileID: 0}
  m_TextStyleHashCode: -1183493901
  m_overrideHtmlColors: 0
  m_faceColor:
    serializedVersion: 2
    rgba: 4294967295
  m_fontSize: %(size)s
  m_fontSizeBase: %(size)s
  m_fontWeight: 400
  m_enableAutoSizing: 0
  m_fontSizeMin: 18
  m_fontSizeMax: 72
  m_fontStyle: 0
  m_HorizontalAlignment: 2
  m_VerticalAlignment: 512
  m_textAlignment: 65535
  m_characterSpacing: 0
  m_wordSpacing: 0
  m_lineSpacing: 0
  m_lineSpacingMax: 0
  m_paragraphSpacing: 0
  m_charWidthMaxAdj: 0
  m_enableWordWrapping: 1
  m_wordWrappingRatios: 0.4
  m_overflowMode: 0
  m_linkedTextComponent: {fileID: 0}
  parentLinkedComponent: {fileID: 0}
  m_enableKerning: 1
  m_enableExtraPadding: 0
  checkPaddingRequired: 0
  m_isRichText: 1
  m_parseCtrlCharacters: 1
  m_isOrthographic: 1
  m_isCullingEnabled: 0
  m_horizontalMapping: 0
  m_verticalMapping: 0
  m_uvLineOffset: 0
  m_geometrySortingOrder: 0
  m_IsTextObjectScaleStatic: 0
  m_VertexBufferAutoSizeReduction: 0
  m_useMaxVisibleDescender: 1
  m_pageToDisplay: 1
  m_margin: {x: 0, y: 0, z: 0, w: 0}
  m_isUsingLegacyAnimationComponent: 0
  m_isVolumetricText: 0
  m_hasFontAssetChanged: 0
  m_baseMaterial: {fileID: 0}
  m_maskOffset: {x: 0, y: 0, z: 0, w: 0}
'''

TMP_INPUT_FIELDS = '''%(selectable)s  m_TextViewport: {fileID: %(viewport)s}
  m_TextComponent: {fileID: %(text)s}
  m_Placeholder: {fileID: %(placeholder)s}
  m_VerticalScrollbar: {fileID: 0}
  m_VerticalScrollbarEventHandler: {fileID: 0}
  m_LayoutGroup: {fileID: 0}
  m_ScrollSensitivity: 1
  m_ContentType: 0
  m_InputType: 0
  m_AsteriskChar: 42
  m_KeyboardType: 0
  m_LineType: 0
  m_HideMobileInput: 0
  m_HideSoftKeyboard: 0
  m_CharacterValidation: 0
  m_RegexValue: 
  m_GlobalPointSize: 14
  m_CharacterLimit: 0
  m_OnEndEdit:
    m_PersistentCalls:
      m_Calls: []
  m_OnSubmit:
    m_PersistentCalls:
      m_Calls: []
  m_OnSelect:
    m_PersistentCalls:
      m_Calls: []
  m_OnDeselect:
    m_PersistentCalls:
      m_Calls: []
  m_OnTextSelection:
    m_PersistentCalls:
      m_Calls: []
  m_OnEndTextSelection:
    m_PersistentCalls:
      m_Calls: []
  m_OnValueChanged:
    m_PersistentCalls:
      m_Calls: []
  m_OnTouchScreenKeyboardStatusChanged:
    m_PersistentCalls:
      m_Calls: []
  m_OnValidateInput: {fileID: 0}
  m_CaretColor: {r: 0.19607843, g: 0.19607843, b: 0.19607843, a: 1}
  m_CustomCaretColor: 0
  m_SelectionColor: {r: 0.65882355, g: 0.80784315, b: 1, a: 0.7529412}
  m_Text: 
  m_CaretBlinkRate: 0.85
  m_CaretWidth: 1
  m_ReadOnly: 0
  m_RichText: 1
  m_GlobalFontAsset: {fileID: 0}
  m_OnFocusSelectAll: 1
  m_ResetOnDeActivation: 1
  m_RestoreOriginalTextOnEscape: 1
  m_isRichTextEditingAllowed: 0
  m_LineLimit: 0
  m_InputValidator: {fileID: 0}
'''


class PrefabBuilder:
    def __init__(self, path, start_id=900000, text_backend=None, project_root=None):
        self.path = path
        self.project_root = (project_root
                             or find_project_root(os.path.dirname(os.path.abspath(path)))
                             or find_project_root())
        self.text_backend = text_backend or detect_text_backend(self.project_root)
        if self.text_backend not in ('tmp', 'ugui'):
            raise ValueError("text_backend must be 'tmp' or 'ugui'")
        self.tmp_font_ref = find_tmp_font_ref(self.project_root)
        with open(path, encoding='utf-8') as f:
            raw = f.read()
        parts = DOC_SEP.split(raw)
        self.preamble = parts[0]
        self.docs = {}
        self.order = []
        for i in range(1, len(parts), 3):
            typ, doc_id, body = parts[i], parts[i + 1], parts[i + 2]
            self.docs[doc_id] = {'t': typ, 'b': body}
            self.order.append(doc_id)
        self._next = max([int(x) for x in self.docs if x.isdigit()] + [start_id - 1]) + 1

    # ---------- 基础操作 ----------

    def new_id(self):
        doc_id = str(self._next)
        self._next += 1
        return doc_id

    def add(self, typ, doc_id, body):
        self.docs[doc_id] = {'t': str(typ), 'b': body}
        self.order.append(doc_id)
        return doc_id

    def append_component(self, go_id, comp_id):
        lines = self.docs[go_id]['b'].split('\n')
        idx = next((i for i, l in enumerate(lines) if l.strip() == 'm_Component:'), None)
        if idx is None:
            raise ValueError('no m_Component in GameObject %s' % go_id)
        j = idx + 1
        while j < len(lines) and lines[j].strip().startswith('- component:'):
            j += 1
        lines.insert(j, '  - component: {fileID: %s}' % comp_id)
        self.docs[go_id]['b'] = '\n'.join(lines)

    def add_child(self, parent_rt, child_rt):
        body = self.docs[parent_rt]['b']
        lines = body.split('\n')
        idx = next((i for i, l in enumerate(lines) if l.strip() == 'm_Children:'), None)
        if idx is None:
            raise ValueError('no m_Children in RectTransform %s' % parent_rt)
        j = idx + 1
        while j < len(lines) and lines[j].strip().startswith('-'):
            j += 1
        lines.insert(j, '  - {fileID: %s}' % child_rt)
        self.docs[parent_rt]['b'] = '\n'.join(lines)

    def find_go(self, name):
        for doc_id, obj in self.docs.items():
            if obj['t'] != '1':
                continue
            m = re.search(r'^  m_Name: (.*)$', obj['b'], re.M)
            if m and m.group(1).strip().strip('"') == name:
                return doc_id
        return None

    def comps(self, go_id):
        return re.findall(r'^  - component: \{fileID: (\d+)\}', self.docs[go_id]['b'], re.M)

    def children(self, rt_id):
        lines = self.docs[rt_id]['b'].split('\n')
        idx = next((i for i, l in enumerate(lines) if l.strip() == 'm_Children:'), None)
        if idx is None:
            return []
        res = []
        for line in lines[idx + 1:]:
            m = re.search(r'fileID: (\d+)', line)
            if line.strip().startswith('-') and m:
                res.append(m.group(1))
            else:
                break
        return res

    def go_of_rt(self, rt_id):
        m = re.search(r'^  m_GameObject: \{fileID: (\d+)\}', self.docs[rt_id]['b'], re.M)
        return m.group(1)

    def name_of(self, go_id):
        m = re.search(r'^  m_Name: (.*)$', self.docs[go_id]['b'], re.M)
        return m.group(1).strip().strip('"') if m else ''

    def guid_of(self, comp_id):
        m = re.search(r'm_Script: \{fileID: 11500000, guid: (\w+)', self.docs[comp_id]['b'])
        return m.group(1) if m else None

    def rt_of(self, go_id):
        for comp_id in self.comps(go_id):
            if self.docs[comp_id]['t'] == '224':
                return comp_id
        raise ValueError('no RectTransform on GameObject %s' % go_id)

    def child_map(self, go_id):
        return {self.name_of(self.go_of_rt(c)): self.go_of_rt(c)
                for c in self.children(self.rt_of(go_id))}

    def comp_of_type(self, go_id, type_name):
        guid = dict(UI_GUID, **TMP_GUID)[type_name]
        return next((c for c in self.comps(go_id) if self.guid_of(c) == guid), None)

    def verify(self):
        body = self.preamble + ''.join(
            '\n--- !u!%s &%s\n%s' % (o['t'], i, o['b']) for i, o in
            ((i, self.docs[i]) for i in self.order))
        refs = re.findall(r'\{fileID: (\d+)\}', body)
        return sorted({r for r in refs if r != '0' and r not in self.docs})

    def save(self):
        missing = self.verify()
        if missing:
            raise RuntimeError('dangling fileID references: %s' % missing)
        out = self.preamble + ''.join(
            '\n--- !u!%s &%s\n%s' % (self.docs[i]['t'], i, self.docs[i]['b'])
            for i in self.order)
        with open(self.path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(out)

    # ---------- 组件模板 ----------

    def game_object(self, name, parent_rt='0', anchors=(0, 0, 1, 1),
                    size=(0, 0), pos=(0, 0), active=True, layer=5):
        """创建 GameObject + RectTransform + CanvasRenderer，返回 (go, rt, cr)。"""
        go_id, rt_id, cr_id = self.new_id(), self.new_id(), self.new_id()
        self.add('1', go_id, '''GameObject:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  serializedVersion: 6
  m_Component:
  - component: {{fileID: {rt}}}
  - component: {{fileID: {cr}}}
  m_Layer: {layer}
  m_Name: {name}
  m_TagString: Untagged
  m_Icon: {{fileID: 0}}
  m_NavMeshLayer: 0
  m_StaticEditorFlags: 0
  m_IsActive: {active}
'''.format(rt=rt_id, cr=cr_id, layer=layer, name=name, active=1 if active else 0))
        self.add('224', rt_id, '''RectTransform:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  m_GameObject: {{fileID: {go}}}
  m_LocalRotation: {{x: 0, y: 0, z: 0, w: 1}}
  m_LocalPosition: {{x: 0, y: 0, z: 0}}
  m_LocalScale: {{x: 1, y: 1, z: 1}}
  m_ConstrainProportionsScale: 0
  m_Children:
  m_Father: {{fileID: {father}}}
  m_LocalEulerAnglesHint: {{x: 0, y: 0, z: 0}}
  m_AnchorMin: {{x: {aminx}, y: {aminy}}}
  m_AnchorMax: {{x: {amaxx}, y: {amaxy}}}
  m_AnchoredPosition: {{x: {px}, y: {py}}}
  m_SizeDelta: {{x: {sx}, y: {sy}}}
  m_Pivot: {{x: 0.5, y: 0.5}}
'''.format(go=go_id, father=parent_rt, aminx=_n(anchors[0]), aminy=_n(anchors[1]),
           amaxx=_n(anchors[2]), amaxy=_n(anchors[3]), px=_n(pos[0]), py=_n(pos[1]),
           sx=_n(size[0]), sy=_n(size[1])))
        self.add('222', cr_id, '''CanvasRenderer:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  m_GameObject: {{fileID: {go}}}
  m_CullTransparentMesh: 1
'''.format(go=go_id))
        return go_id, rt_id, cr_id

    # 兼容旧脚本里的命名
    make_go = game_object

    def image(self, go_id, color=(1, 1, 1, 1), raycast=True):
        comp_id = self.new_id()
        self.add('114', comp_id, '''MonoBehaviour:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  m_GameObject: {{fileID: {go}}}
  m_Enabled: 1
  m_EditorHideFlags: 0
  m_Script: {{fileID: 11500000, guid: {guid}, type: 3}}
  m_Name: 
  m_EditorClassIdentifier: 
  m_Material: {{fileID: 0}}
  m_Color: {{r: {r}, g: {g}, b: {b}, a: {a}}}
  m_RaycastTarget: {raycast}
  m_RaycastPadding: {{x: 0, y: 0, z: 0, w: 0}}
  m_Maskable: 1
  m_OnCullStateChanged:
    m_PersistentCalls:
      m_Calls: []
  m_Sprite: {{fileID: 0}}
  m_Type: 0
  m_PreserveAspect: 0
  m_FillCenter: 1
  m_FillMethod: 4
  m_FillAmount: 1
  m_FillClockwise: 1
  m_FillOrigin: 0
  m_UseSpriteMesh: 0
  m_PixelsPerUnitMultiplier: 1
'''.format(go=go_id, guid=UI_GUID['Image'], r=_n(color[0]), g=_n(color[1]),
           b=_n(color[2]), a=_n(color[3]), raycast=1 if raycast else 0))
        self.append_component(go_id, comp_id)
        return comp_id

    def text(self, go_id, value='', size=12, color=(0.91, 0.92, 0.94, 1), align=3,
             font=None):
        if self.text_backend == 'tmp':
            # TMP 没有 align 参数（默认水平居中 + 垂直居中）；font 视为 TMP 字体资源引用。
            return self.tmp_text(go_id, value, size, color, font_ref=font)
        comp_id = self.new_id()
        self.add('114', comp_id, '''MonoBehaviour:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  m_GameObject: {{fileID: {go}}}
  m_Enabled: 1
  m_EditorHideFlags: 0
  m_Script: {{fileID: 11500000, guid: {guid}, type: 3}}
  m_Name: 
  m_EditorClassIdentifier: 
  m_Material: {{fileID: 0}}
  m_Color: {{r: {r}, g: {g}, b: {b}, a: {a}}}
  m_RaycastTarget: 0
  m_RaycastPadding: {{x: 0, y: 0, z: 0, w: 0}}
  m_Maskable: 1
  m_OnCullStateChanged:
    m_PersistentCalls:
      m_Calls: []
  m_FontData:
    m_Font: {font}
    m_FontSize: {size}
    m_FontStyle: 0
    m_BestFit: 0
    m_MinSize: 1
    m_MaxSize: 100
    m_Alignment: {align}
    m_AlignByGeometry: 0
    m_RichText: 1
    m_HorizontalOverflow: 0
    m_VerticalOverflow: 1
    m_LineSpacing: 1
  m_Text: "{text}"
'''.format(go=go_id, guid=UI_GUID['Text'], r=_n(color[0]), g=_n(color[1]),
           b=_n(color[2]), a=_n(color[3]), font=font or BUILTIN_FONT,
           size=size, align=align, text=_escape(value)))
        self.append_component(go_id, comp_id)
        return comp_id

    def button(self, go_id, image_id):
        comp_id = self.new_id()
        self.add('114', comp_id, '''MonoBehaviour:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  m_GameObject: {{fileID: {go}}}
  m_Enabled: 1
  m_EditorHideFlags: 0
  m_Script: {{fileID: 11500000, guid: {guid}, type: 3}}
  m_Name: 
  m_EditorClassIdentifier: 
{selectable}  m_OnClick:
    m_PersistentCalls:
      m_Calls: []
'''.format(go=go_id, guid=UI_GUID['Button'],
           selectable=SELECTABLE.format(target=image_id)))
        self.append_component(go_id, comp_id)
        return comp_id

    def input_field(self, go_id, image_id, text_id, placeholder_id):
        comp_id = self.new_id()
        self.add('114', comp_id, '''MonoBehaviour:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  m_GameObject: {{fileID: {go}}}
  m_Enabled: 1
  m_EditorHideFlags: 0
  m_Script: {{fileID: 11500000, guid: {guid}, type: 3}}
  m_Name: 
  m_EditorClassIdentifier: 
{selectable}  m_TextComponent: {{fileID: {text}}}
  m_Placeholder: {{fileID: {placeholder}}}
  m_ContentType: 0
  m_InputType: 0
  m_AsteriskChar: 42
  m_KeyboardType: 0
  m_LineType: 0
  m_HideMobileInput: 0
  m_CharacterValidation: 0
  m_CharacterLimit: 0
  m_OnSubmit:
    m_PersistentCalls:
      m_Calls: []
  m_OnDidEndEdit:
    m_PersistentCalls:
      m_Calls: []
  m_OnValueChanged:
    m_PersistentCalls:
      m_Calls: []
  m_CaretColor: {{r: 0.19607843, g: 0.19607843, b: 0.19607843, a: 1}}
  m_CustomCaretColor: 0
  m_SelectionColor: {{r: 0.65882355, g: 0.80784315, b: 1, a: 0.7529412}}
  m_Text: 
  m_CaretBlinkRate: 0.85
  m_CaretWidth: 1
  m_ReadOnly: 0
  m_ShouldActivateOnSelect: 1
'''.format(go=go_id, guid=UI_GUID['InputField'],
           selectable=SELECTABLE.format(target=image_id),
           text=text_id, placeholder=placeholder_id))
        self.append_component(go_id, comp_id)
        return comp_id

    def rect_mask2d(self, go_id, padding=(0, 0, 0, 0), softness=(0, 0)):
        comp_id = self.new_id()
        self.add('114', comp_id, '''MonoBehaviour:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  m_GameObject: {{fileID: {go}}}
  m_Enabled: 1
  m_EditorHideFlags: 0
  m_Script: {{fileID: 11500000, guid: {guid}, type: 3}}
  m_Name: 
  m_EditorClassIdentifier: 
  m_Padding: {{x: {x}, y: {y}, z: {z}, w: {w}}}
  m_Softness: {{x: {sx}, y: {sy}}}
'''.format(go=go_id, guid=UI_GUID['RectMask2D'], x=_n(padding[0]), y=_n(padding[1]),
           z=_n(padding[2]), w=_n(padding[3]), sx=_n(softness[0]), sy=_n(softness[1])))
        self.append_component(go_id, comp_id)
        return comp_id

    def tmp_text(self, go_id, value='', size=12, color=(0.91, 0.92, 0.94, 1),
                 raycast=True, font_ref=None, shared_material_ref=None):
        """TextMeshProUGUI 组件。font_ref 省略时自动使用工程 TMP 默认字体。"""
        comp_id = self.new_id()
        if font_ref is None:
            font_ref = self.tmp_font_ref
        if shared_material_ref is None:
            m = re.search(r'guid: (\w+)', font_ref)
            shared_material_ref = ('{fileID: %s, guid: %s, type: 2}' %
                                   (TMP_DEFAULT_MATERIAL_ID, m.group(1))) if m else '{fileID: 0}'
        self.add('114', comp_id, TMP_TEXT % {
            'go': go_id, 'guid': TMP_GUID['TextMeshProUGUI'],
            'r': _n(color[0]), 'g': _n(color[1]), 'b': _n(color[2]), 'a': _n(color[3]),
            'raycast': 1 if raycast else 0, 'size': _n(size),
            'text': _escape(value), 'font': font_ref, 'shared': shared_material_ref,
        })
        self.append_component(go_id, comp_id)
        return comp_id

    def tmp_input_field(self, go_id, image_id, text_id, placeholder_id, viewport_rt):
        """TMP_InputField 组件；viewport_rt 指向带 RectMask2D 的 Text Area 节点。"""
        comp_id = self.new_id()
        fields = TMP_INPUT_FIELDS % {
            'selectable': SELECTABLE.format(target=image_id),
            'viewport': viewport_rt, 'text': text_id, 'placeholder': placeholder_id,
        }
        body = '''MonoBehaviour:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  m_GameObject: {{fileID: {go}}}
  m_Enabled: 1
  m_EditorHideFlags: 0
  m_Script: {{fileID: 11500000, guid: {guid}, type: 3}}
  m_Name: 
  m_EditorClassIdentifier: 
'''.format(go=go_id, guid=TMP_GUID['TMP_InputField']) + fields
        self.add('114', comp_id, body)
        self.append_component(go_id, comp_id)
        return comp_id

    def mono(self, go_id, script_guid, fields=''):
        """挂自定义 MonoBehaviour；fields 为已经缩进两格的字段行。"""
        comp_id = self.new_id()
        body = '''MonoBehaviour:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  m_GameObject: {{fileID: {go}}}
  m_Enabled: 1
  m_EditorHideFlags: 0
  m_Script: {{fileID: 11500000, guid: {guid}, type: 3}}
  m_Name: 
  m_EditorClassIdentifier: 
'''.format(go=go_id, guid=script_guid)
        if fields:
            body += fields.rstrip('\n') + '\n'
        self.add('114', comp_id, body)
        self.append_component(go_id, comp_id)
        return comp_id

    # ---------- 组合控件 ----------

    def make_button(self, parent_rt, name, x, y, label, width=80, height=24):
        go, rt, _ = self.game_object(name, parent_rt, (0, 1, 0, 1),
                                     (width, height), (x, y))
        img = self.image(go, (0.13, 0.15, 0.22, 1))
        tgo, trt, _ = self.game_object('Text', rt, (0, 0, 1, 1), (0, 0), (0, 0))
        self.text(tgo, label, 12)
        btn = self.button(go, img)
        self.add_child(rt, trt)
        self.add_child(parent_rt, rt)
        return btn

    def make_input(self, parent_rt, name, y, label, width=360, height=24):
        go, rt, _ = self.game_object(name, parent_rt, (0, 1, 1, 1),
                                     (width, height), (width / 2.0, y))
        img = self.image(go, (0.11, 0.13, 0.18, 1))
        if self.text_backend == 'tmp':
            # TMP_InputField 需要带 RectMask2D 的 Text Area 作为 viewport。
            vgo, vrt, _ = self.game_object('Text Area', rt, (0, 0, 1, 1), (-16, -4), (0, 0))
            self.rect_mask2d(vgo)
            tgo, trt, _ = self.game_object('Text', vrt, (0, 0, 1, 1), (0, 0), (0, 0))
            text_id = self.tmp_text(tgo, '', 12)
            pgo, prt, _ = self.game_object('Placeholder', vrt, (0, 0, 1, 1), (0, 0), (0, 0))
            placeholder_id = self.tmp_text(pgo, label, 12, color=(0.45, 0.47, 0.52, 1),
                                           raycast=False)
            inp = self.tmp_input_field(go, img, text_id, placeholder_id, vrt)
            self.add_child(vrt, trt)
            self.add_child(vrt, prt)
            self.add_child(rt, vrt)
            self.add_child(parent_rt, rt)
            return inp
        tgo, trt, _ = self.game_object('Text', rt, (0, 0, 1, 1), (-12, -2), (0, 0))
        text_id = self.text(tgo, '', 12)
        pgo, prt, _ = self.game_object('Placeholder', rt, (0, 0, 1, 1), (-12, -2), (0, 0))
        placeholder_id = self.text(pgo, label, 12, color=(0.45, 0.47, 0.52, 1))
        inp = self.input_field(go, img, text_id, placeholder_id)
        self.add_child(rt, trt)
        self.add_child(rt, prt)
        self.add_child(parent_rt, rt)
        return inp
