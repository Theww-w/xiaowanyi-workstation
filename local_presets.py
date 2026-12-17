"""Local fixed preset library (8 sets/product) & reference-subtitle plan builder — zero DeepSeek calls."""
import re
import secrets
from pathlib import Path


SCISSOR_PRESETS = [
    {
        'hook': '家里做饭别再拿菜刀剁鸡剁骨头崩得满台面血水了，前几天花四十九块九买普通剪刀没发货的赶紧去退，今天这把重工鸡骨剪只要二十四块九',
        'mid': ['先看实测剪{f}，加厚不锈钢一刀下去咔嚓直接断开，不崩口也不打滑', '连硬电线都能轻松剪断，再用铁勺敲一下刀刃听听这清脆的金属声，双铆钉加固拉丝工艺真扎实', '刀背还能刮鱼鳞、开瓶盖、中间锯齿夹核桃，处理{f}和{f}照样一把全搞定'],
        'end': '今天工厂直发只要二十四块九，满意留下不满意直接退，下方库存不多趁有货赶紧拍',
    },
    {
        'hook': '二十四块九的鸡骨剪能剪断电线你信吗？听这铁勺敲击的清脆钢音，以前花三四十买薄铁皮剪刀的真心亏大了',
        'mid': ['对准{f}咔嚓一剪干净利落，以后炖鸡杀鱼再也不用剁得咚咚响还溅一身汁水', '双铆钉死死咬合不松动，剪{f}像剪纸一样顺滑，水龙头一冲就干干净净', '一物多用还能刮鱼鳞开瓶盖夹核桃，连{f}都能一剪到位省时又省力'],
        'end': '二十四块九给厨房换把硬核好剪刀，支持试用，点击下方链接抢到就是赚到',
    },
    {
        'hook': '听劝！厨房备菜真别老用菜刀硬剁了，二十四块九拿下这把一体锻造重工鸡骨剪，用过一次就再也回不去',
        'mid': ['先拿{f}试刀，厚实刀刃稳稳咬住，一合就断一点不费手腕', '极端测试剪电线照样咔嚓过，铁勺一敲回声清脆，双铆钉细节经得起放大看', '顺手还能刮鱼鳞、夹核桃、处理{f}和{f}，做完饭一冲即净不留腥味'],
        'end': '今天福利价只要二十四块九，不是天天都有这个价，需要直接点下方小黄车带走',
    },
    {
        'hook': '租房做饭或者天天给家人煲汤的姐妹看过来，花四五十买大品牌不如试试这把二十四块九的硬核鸡骨剪',
        'mid': ['看这{f}，不用砧板不用剁，正手一握咔嚓一剪直接落盘', '不锈钢高温淬火锻造，铁勺敲击叮当响，连硬电线都能干脆剪断不变形', '日常处理{f}、{f}顺手得很，刀背刮鱼鳞、手柄开瓶盖样样行'],
        'end': '二十四块九买回家天天都能用得上，不满意随时退，赶紧点下方链接看看还有没有库存',
    },
    {
        'hook': '以前剁个鸡爪排骨满灶台都是碎骨渣，直到换了这把二十四块九的双铆钉鸡骨剪，做饭效率直接翻倍',
        'mid': ['实测剪{f}一刀到位不扯皮，切口齐齐整整看着就解压', '硬核背书直接看细节：双铆钉加固、拉丝刀面、铁勺敲击声清脆，剪电线都不卷刃', '一剪多用还能处理{f}、{f}、刮鱼鳞夹核桃，水一冲就亮晶晶'],
        'end': '二十四块九性价比直接拉满，库存有限先拍先发，家里厨房备一把准没错',
    },
    {
        'hook': '做饭真离不开一把趁手的剪刀，你看这刀刃多厚实',
        'mid': ['对准{f}咔嚓一剪，干脆利落直接掉下来', '处理{f}也超顺手，一刀就断不拖泥带水', '换{f}再试一下，轻轻一夹就断特别省力'],
        'end': '正手握着顺手不硌手，家里厨房真得备上一把',
    },
    {
        'hook': '每次在厨房备菜，我最爱用的就是这把剪刀',
        'mid': ['剪{f}的时候一刀下去直接断开，看着就解压', '平时弄{f}也不用老拿菜刀，咔嚓一下齐刷刷的', '就连{f}也能稳稳一剪搞定，一点不费劲'],
        'end': '用完水龙头一冲就干净，天天做饭省心多了',
    },
    {
        'hook': '家里剪刀总卡肉的，真心建议换这把试试',
        'mid': ['你看这{f}，对准一剪直接落案板，干净利落', '再剪{f}也是稳稳当当，一刀到位不粘连', '像{f}这种照样轻松拿捏，手感特别扎实'],
        'end': '做完饭随手一冲就清爽，居家过日子太实用了',
    },
    {
        'hook': '给爸妈厨房也换了这把剪刀，他们天天夸好用',
        'mid': ['平时剪{f}不用费大劲，轻轻一合就断了', '备餐处理{f}快得很，几秒钟就收拾利索', '剪{f}照样清脆利落，完全不会打滑'],
        'end': '握感舒服又扎实，家里做饭真的少不了它',
    },
    {
        'hook': '下班回家想快点吃上饭，这把厨房剪刀太帮大忙了',
        'mid': ['直接拿来剪{f}，咔嚓一刀就断，连砧板都少洗', '剪{f}也是又快又整齐，省下好多备菜时间', '再对付{f}同样一剪就落，节奏特别爽快'],
        'end': '一把顶好多工具，懒人做饭幸福感直线上升',
    },
    {
        'hook': '以前觉得剪刀都差不多，用过这把才发现差别真大',
        'mid': ['实测剪{f}，刀口咬合紧实，一刀就干脆断开', '接着剪{f}，顺滑不卡顿，切口齐齐整整', '再试{f}，厚实刀刃一剪到底特别有底气'],
        'end': '正手拿着刚刚好，真心推荐每个爱做饭的家庭',
    },
    {
        'hook': '周末在家做顿好吃的，备菜全靠这把厚实剪刀',
        'mid': ['先拿{f}开个头，咔嚓一剪直接掉下来太痛快', '再来剪{f}，一刀利落不扯皮，看着就舒服', '最后处理{f}也毫不费力，一气呵成'],
        'end': '好握好洗又耐用，用顺手了真离不开',
    },
    {
        'hook': '厨房里最容易被忽略的好物，其实就是一把好剪刀',
        'mid': ['你看剪{f}多轻松，一下就断完全不用反复剪', '日常剪{f}也是随手一夹就搞定，特别顺心', '碰上{f}照样干脆利落，省力又省时'],
        'end': '买一把能用好久，每天下厨心情都变好了',
    },
]

PEELER_PRESETS = [
    {
        'hook': '家里这把宽口削皮器，顺着往下削真的太丝滑了',
        'mid': ['拿{f}试一下，从上往下轻轻一拉果皮就下来了', '换{f}继续往下削，薄薄一层不浪费果肉', '再削{f}也是一气呵成，顺滑不卡顿'],
        'end': '正手握着稳稳当当，家里天天吃水果太方便了',
    },
    {
        'hook': '以前削皮老是一顿一顿的，换了这把才知道多顺手',
        'mid': ['你看这{f}，刀口贴着顺手往下一拉，整条皮就下来了', '削{f}也特别轻松，轻轻一滑又薄又匀', '哪怕是{f}照样稳稳贴合，一点不打滑'],
        'end': '一家人吃水果备菜都省事，厨房小神器实至名归',
    },
    {
        'hook': '给家人准备饭后水果，有这把宽头削皮器快多了',
        'mid': ['先削个{f}，顺着往下轻轻一拉，果皮薄得透光', '再来个{f}，一刀顺到底，完全不费手腕', '平时做菜削{f}也是几下就搞定，特别利索'],
        'end': '握柄舒服不累手，用完一冲就干干净净',
    },
    {
        'hook': '做饭备菜最怕削皮费劲，你一定要试试这把',
        'mid': ['实测削{f}，横刃贴合度高，顺着一拉就起皮', '换到{f}同样丝滑，果皮干脆利落一整条', '处理{f}也是稳稳当当，厨房效率直接翻倍'],
        'end': '日常削瓜果蔬菜就靠它，真的一用就爱上',
    },
    {
        'hook': '我妈来我家做饭，用完这把削皮器直接让我给她也买一把',
        'mid': ['你看削{f}多省力，正手拿着顺着往下一滑就行', '再削{f}，皮薄肉完整，一点不浪费', '就连{f}也能轻松削平，手感特别好'],
        'end': '老人小孩都能顺手用，居家过日子太贴心了',
    },
    {
        'hook': '宽口横刃用起来到底有多爽？现场给你削几个看看',
        'mid': ['先来削{f}，从上往下一拉到底，流畅得不行', '接着换{f}，轻轻一刮薄薄一层就掉了', '再来试试{f}，依旧顺滑不卡壳'],
        'end': '正手握持自然省力，厨房抽屉里必须常备一把',
    },
    {
        'hook': '每天下厨都要削各种果蔬，工具趁手真的太重要了',
        'mid': ['像{f}这种，顺着往下一拉就削得干干净净', '换个{f}试试，薄厚均匀还不伤果肉', '平时炖菜削{f}也是刷刷几下就完事'],
        'end': '小巧好收纳又耐用，每天用着都特别舒心',
    },
    {
        'hook': '削水果想要又快又薄不浪费，选这把宽头削皮器就对了',
        'mid': ['拿{f}实测一下，顺手往下拉，整条薄皮轻松分离', '再换{f}，贴合弧度不卡顿，手感特别解压', '削{f}也一样轻松自如，几秒钟就搞定'],
        'end': '颜值高又实用，家里厨房备上一把准没错',
    },
]

STEAMER_PRESETS = [
    {
        'hook': '家里爱吃蒸菜的，这个圆形蒸盘真的太省心了',
        'mid': ['双手端起稳稳放锅沿上，蒸个{f}受热特别均匀', '早上拿它热一盘{f}，透汽快松软不积水', '顺便再蒸点{f}，原汁原味营养全留住'],
        'end': '贴合锅口稳当不晃，一家人的暖心三餐全靠它',
    },
    {
        'hook': '每天给家人做健康早餐，我用得最多的就是这个蒸盘',
        'mid': ['直接把{f}摆上去架在锅沿，几分钟就热气腾腾', '周末蒸一盘{f}，掀开盖子香气扑鼻太诱人', '平时蒸{f}也特别方便，一盘装得下全家份量'],
        'end': '好端好放又好洗，厨房里有它幸福感满满',
    },
    {
        'hook': '以前蒸菜总怕盘子晃来晃去，换了这个蒸盘稳多了',
        'mid': ['你看双手端着往锅沿一放，蒸{f}稳稳当当的', '再蒸一盘{f}，上汽均匀受热透，口感特别好', '用来蒸{f}也刚刚好，清淡健康不油腻'],
        'end': '家里炒锅汤锅都能搭，实用性真的拉满',
    },
    {
        'hook': '下班回家不想吃太油腻，用这个蒸盘做顿清淡晚餐',
        'mid': ['摆上鲜嫩的{f}架上锅，开火蒸一会儿就能开饭', '顺手热几个{f}，软乎乎的一点不干硬', '再来点{f}一起蒸，热乎乎吃着真舒服'],
        'end': '省时省力少油烟，居家做饭真的离不开它',
    },
    {
        'hook': '家里来客要做硬菜，这个大蒸盘派上大用场了',
        'mid': ['先蒸一道{f}，端放稳当，出锅品相特别漂亮', '再热一盘{f}，透汽均匀，大家吃着都夸香', '平时日常蒸{f}也天天用得上，一点不闲置'],
        'end': '厚实耐用贴合锅沿，买回家绝对不吃灰',
    },
    {
        'hook': '给老人孩子做饭讲究营养健康，这个蒸盘我真心推荐',
        'mid': ['早上把{f}放上去一蒸，热气腾腾吃着特暖胃', '中午蒸点{f}，鲜嫩多汁又好消化', '晚上再蒸盘{f}，原汁原味全家都爱吃'],
        'end': '双手端取稳当省心，每天下厨都更轻松了',
    },
    {
        'hook': '厨房里真正能天天用上的好物，这个蒸盘算一个',
        'mid': ['放上{f}往锅沿一架，严丝合缝特别稳妥', '蒸{f}的时候上汽快，省火又省时间', '再蒸点{f}当配菜，一锅轻松搞定一桌饭'],
        'end': '用完一冲就干干净净，居家过日子太值了',
    },
    {
        'hook': '天气转凉就想吃口热乎的，有这个蒸盘太方便了',
        'mid': ['摆好{f}直接上锅蒸，热气冒起来满满烟火气', '再蒸一盘{f}，松软香甜老人小孩都抢着吃', '平时热{f}也是随手一放，几分钟就能开动'],
        'end': '扎实稳当贴合锅口，爱做饭的家庭闭眼入',
    },
]

_HUMAN_BG_POOL = [
    'Bright airy Nordic-style home kitchen with light oak countertop and morning sunlight; a lively young woman in a cream knit sweater speaking in a bright, punchy, enthusiastic viral Douyin e-commerce creator voice with crisp articulation and infectious excitement, NO subtitles, NO watermarks.',
    'Warm lived-in Chinese family kitchen with soft yellow pendant light and walnut cabinets; a cheerful young mom in a beige apron speaking in an expressive, persuasive viral Douyin live-commerce Mandarin female voice with brisk rhythm, NO subtitles, NO watermarks.',
    'Modern sleek dark-slate kitchen with stainless steel backsplash and cool daylight; a confident male creator in a charcoal-gray apron speaking in a punchy, energetic viral Douyin product-review Mandarin male voice, relaxed real-human hands, NO subtitles, NO watermarks.',
    'Cozy traditional tiled home kitchen with warm daylight and green potted plants; a friendly auntie in a plaid apron speaking in an earnest, high-energy viral Douyin kitchen-goods host voice, genuine lived-in atmosphere, NO subtitles, NO watermarks.',
    'Minimalist black-and-white marble island kitchen with crisp studio-like window light; an energetic young man in a casual dark t-shirt speaking in a fast-paced, charismatic viral Douyin creator Mandarin voice, NO subtitles, NO watermarks.',
    'Sage-green vintage modern kitchen with brass accents and afternoon sunbeams; a stylish woman in a light linen shirt speaking in a crisp, magnetic viral Douyin hit-product narrator voice, NO subtitles, NO watermarks.',
]


STEAMER_PRESETS.extend([
    {
        'hook': '自从入手了这个蒸箱平替，家里炒锅直接秒变大蒸锅',
        'mid': [
            '早上蒸个{f}，快手早餐省时又省心',
            '晚上聚餐蒸{f}，鲜嫩出锅分分钟搞定',
            '阶梯式设计太聪明了，30、32、34厘米炒锅全都能卡稳',
        ],
        'end': '密布蒸孔受热均匀还能当沥水篮洗菜，厨房备上一个太实用了',
    },
    {
        'hook': '厨房不想买大蒸锅占地方的，这个不锈钢蒸盘直接闭眼入',
        'mid': [
            '往家里炒锅上一卡，蒸{f}受热又快又均匀',
            '平时热{f}也不用另外刷大锅，一盘轻松搞定',
            '三个台阶设计严丝合缝，端放稳当不晃动',
        ],
        'end': '无涂层好清洗，洗菜沥水蒸菜一盘全能用',
    },
    {
        'hook': '自从家里备了这个圆形蒸盘，每天做早饭都快了十来分钟',
        'mid': [
            '早上放上{f}往黑锅上一架，上汽特别快',
            '晚上再蒸个{f}，原汁原味吃着特健康',
            '大口径一次装得多，一家人吃刚刚好',
        ],
        'end': '用完水冲一下就干净，收纳还不占地方',
    },
    {
        'hook': '家里只有一口炒锅也能轻松蒸大菜，全靠这个阶梯蒸盘',
        'mid': [
            '摆上{f}直接架锅沿上，稳稳当当不漏气',
            '再蒸一盘{f}，松软鲜嫩特别入味',
            '不同口径的锅都能稳稳卡住，太省心了',
        ],
        'end': '天天做饭都能用上，居家实用度拉满',
    },
])

SCISSOR_PRESETS.extend([
    {
        'hook': '别再用钝剪刀跟食材较劲了，试试这把厚实厨房剪',
        'mid': [
            '悬空对准{f}咔嚓一剪，干脆利落直接断开',
            '再剪{f}也是一刀到位，完全不卡肉不打滑',
            '就连{f}都能轻松剪断，省力又顺手',
        ],
        'end': '正手握着不累手，用完一冲就干干净净',
    },
    {
        'hook': '过年过节备硬菜，厨房里最省力的就是这把剪刀',
        'mid': [
            '拿着{f}一剪就断，比菜刀剁省事多了',
            '处理{f}也是咔嚓几下搞定，干净又利索',
            '剪{f}同样稳稳当当，切口整齐不碎渣',
        ],
        'end': '厚实耐用握感舒服，家里做饭真的离不开',
    },
    {
        'hook': '做饭最烦剁得案板咚咚响，换成这把剪刀安静又利落',
        'mid': [
            '直接拿着{f}悬空一剪，一下就断太解压了',
            '换{f}继续剪，刀刃咬合紧实一点不打滑',
            '再剪{f}照样一气呵成，备菜速度翻倍',
        ],
        'end': '好握好洗不占地方，爱下厨的真得备一把',
    },
])

PEELER_PRESETS.extend([
    {
        'hook': '削皮总削得厚薄不均还卡顿？换这把宽口削皮器试试',
        'mid': [
            '拿{f}顺着往下一拉，果皮又薄又完整',
            '再削{f}也是丝滑到底，完全不费手腕',
            '哪怕大个的{f}也能几下削干净，太顺手了',
        ],
        'end': '正手握着稳稳的，吃水果备菜天天用得上',
    },
    {
        'hook': '家里老人小孩爱吃水果，这把宽头削皮器帮大忙了',
        'mid': [
            '削{f}轻轻往下一滑，薄薄一层皮就下来了',
            '换{f}接着削，贴合果面不卡壳不浪费肉',
            '平时削{f}也是刷刷几下搞定，省时又省力',
        ],
        'end': '手感舒服好清洗，厨房抽屉里必须备一把',
    },
    {
        'hook': '真正好用的削皮器，一上手就知道有多顺滑',
        'mid': [
            '你看削这{f}，从上往下轻轻一拉直接起皮',
            '再来削{f}，干脆利落一整条，看着就舒服',
            '处理{f}照样稳稳贴合，一点不费劲',
        ],
        'end': '小巧耐用又顺手，用过一次就离不了',
    },
])


STEAMER_PRESETS.extend([
    {
        'hook': '家里只有一口普通炒锅也能天天吃蒸菜，全靠这个三台阶不锈钢蒸盘',
        'mid': [
            '早上急着上班，往黑铁锅沿上一卡直接蒸{f}，上汽快省时间',
            '中午回家热个{f}，透汽均匀不积水，吃着跟刚出锅一样软乎',
            '晚上家人聚餐蒸{f}，鲜嫩多汁营养全锁住，一盘装得下全家份量',
            '三个同心台阶严丝合缝卡稳锅口，无涂层304材质用着特安心',
        ],
        'end': '洗菜还能当沥水篮，用完水一冲就干净，厨房备一个真值',
    },
    {
        'hook': '别再买占地又难洗的大蒸锅了，这个圆形蒸盘直接让炒锅秒变蒸箱',
        'mid': [
            '先放上{f}卡在炒锅边缘，密布蒸孔受热特别均匀',
            '平时蒸{f}也是几分钟就透汽，鲜香扑鼻看着就流口水',
            '再来一盘{f}，原汁原味不串味，老人小孩都抢着吃',
            '光滑无耳设计不占空间，大小炒锅都能稳稳卡住不晃动',
        ],
        'end': '每天三餐都能用上，省心省力又健康，居家厨房必备好物',
    },
])

SCISSOR_PRESETS.extend([
    {
        'hook': '以前在厨房剁肉切菜总震得台面响，直到换了这把重型鸡骨厨房剪',
        'mid': [
            '你看拿{f}实测，悬空对准一夹一合，咔嚓一下直接剪断落下来',
            '再换{f}试试，厚实锋利刀刃咬合紧实，完全不打滑也不费手腕',
            '处理{f}同样干脆利落，剪一个换一个节奏超快，砧板都少洗一块',
            '还有难搞的{f}，一剪到底齐齐整整，比菜刀剁省事安全太多了',
        ],
        'end': '正手握着舒服扎实，用完水龙头一冲就干净，爱做饭的闭眼入',
    },
    {
        'hook': '家里做硬菜老嫌菜刀费劲？这把厚实厨房剪刀真的能顶半个厨师',
        'mid': [
            '先拿{f}开个头，刀刃张开夹住咔嚓一剪，骨肉瞬间分离',
            '接着剪{f}，利落不拖泥带水，几秒钟就收拾得整整齐齐',
            '平时备菜剪{f}也是随手一夹就断，连手都不用沾太多油',
            '再试{f}照样稳稳拿捏，省时省力又静音，晚上做饭也不吵人',
        ],
        'end': '金属厚实耐用不卷刃，居家过日子厨房里必须备上一把',
    },
])

PEELER_PRESETS.extend([
    {
        'hook': '削水果削到手酸还坑坑洼洼？这把宽口横刃削皮器一拉到底太丝滑了',
        'mid': [
            '先拿{f}试一下，从上往下轻轻一拉，整条薄皮顺滑分离',
            '换{f}继续往下削，刀口紧贴果面不打滑，一点不浪费果肉',
            '再来削{f}，宽口设计一刀下去面积大，几秒钟就削得干干净净',
            '哪怕表皮硬一点的{f}，照样一气呵成流畅到底，手感特别解压',
        ],
        'end': '正手握持稳当不累手，吃水果备菜天天用得上，真心推荐',
    },
    {
        'hook': '每天给家人切水果备菜，有这把宽头削皮器效率直接翻倍',
        'mid': [
            '你看削{f}多轻松，顺着往下轻轻一滑，薄薄一层皮就掉了',
            '换到{f}同样丝滑不卡顿，果肉完整又漂亮，看着就有食欲',
            '平时炖菜削{f}也是刷刷几下搞定，再也不用跟硬皮较劲',
            '不锈钢横刃锋利好冲水，用完一冲即净不藏污纳垢',
        ],
        'end': '小巧顺手好收纳，家里老人小孩都能轻松用，厨房常备神器',
    },
])


_EXTRA_SCISSOR_HOOKS = [
    '真后悔没早点换这把厨房剪，备菜速度直接快一半',
    '家里做饭总嫌剁骨头太吵？试试这把静音利器',
    '拆箱就爱上的厨房硬货，今天拿它实测几道硬菜',
    '朋友来我家吃饭，看我用这把剪刀直接问我要链接',
    '厨房里真正能用十年的好工具，这把剪刀算一个',
    '别再拿普通剪刀剪肉了，容易卷刃还费手腕',
    '今天手把手教你怎么用厨房剪，备菜比菜刀还利索',
    '近距离看看这把剪刀的厚实刀刃，质感真的没话说',
    '下班十分钟搞定晚饭，全靠这把顺手的小剪刀',
    '给老妈厨房换上这把剪刀后，她天天做饭都在夸',
    '周末在家做顿大餐，从处理食材开始就这么解压',
    '一把好剪刀能省掉多少麻烦？现场剪给你看就知道了',
    '实话实说，这把厨房剪刀是我今年买得最值的小工具',
    '以前备菜半小时，现在拿它咔嚓几下五分钟搞定',
    '不管你是厨房新手还是老手，这把剪刀都太好上手了',
    '怕菜板串味又懒得天天刷砧板？直接拿它悬空剪',
    '看这干脆利落的剪切手感，用过一次就再也回不去',
]
for _h in _EXTRA_SCISSOR_HOOKS:
    SCISSOR_PRESETS.append({
        'hook': _h,
        'mid': [
            '悬空拿着{f}，刀刃张开咔嚓一合直接剪断',
            '换{f}继续实测，厚实金属刀口咬合紧实不打滑',
            '处理{f}也是瞬间搞定，切口整齐又利落',
            '再剪{f}照样毫不费力，一气呵成特别省心',
        ],
        'end': '正手握着舒服稳当，用完水一冲就干净，居家做饭必备',
    })

_EXTRA_PEELER_HOOKS = [
    '削水果总削断皮？那是因为你没用对这把宽口削皮器',
    '今天开箱实测这把网红削皮器，到底顺不顺手一看便知',
    '自从家里换了这把削皮器，连小孩都抢着帮忙削水果',
    '很多人不知道削皮器还能这么顺滑，带你近距离看看刀口',
    '家里每天吃苹果梨子，备一把好用的削皮器太重要了',
    '教你一个不伤果肉的削皮小技巧，顺着往下轻轻一拉就行',
    '这把削皮器的弧度贴合度绝了，削啥都像德芙一样丝滑',
    '老式削皮器老卡壳？试试这把宽头横刃的新款设计',
    '周末给全家做水果拼盘，几下就削好一桌',
    '别看它个头小，削起厚皮瓜果来比大刀还稳当',
    '实测对比一下就知道，好刀口削出来的果皮有多薄',
    '厨房里天天都要用的高频小物件，选对一把能用好久',
    '我妈来我家做客，试用一次就让我直接给她带两把',
    '近看这不锈钢横刃做工，光亮扎实一点不生锈',
    '以前削大瓜果手腕酸，现在顺着往下一滑轻松搞定',
    '颜值在线手感又好，挂在厨房墙上看着都舒心',
    '追求极简高效备菜的姐妹，这把削皮器闭眼冲就对了',
]
for _h in _EXTRA_PEELER_HOOKS:
    PEELER_PRESETS.append({
        'hook': _h,
        'mid': [
            '拿{f}实测一下，从上往下轻轻一拉果皮就下来了',
            '换{f}接着往下削，又薄又匀完全不浪费果肉',
            '再削{f}也是流畅到底，贴合表面一点不卡顿',
            '哪怕大个的{f}照样几下削干净，省时又省力',
        ],
        'end': '正手握持稳稳当当，好冲洗不藏污，居家天天用得上',
    })

_EXTRA_STEAMER_HOOKS = [
    '家里炒锅别只用来炒菜了，搭上这个蒸盘秒变大蒸锅',
    '今天开箱这个三台阶不锈钢蒸盘，适配家里各种口径炒锅',
    '租房党和小户型厨房救星，再也不用买占地方的大蒸锅',
    '朋友来家里做客，看我用炒锅直接蒸大菜都惊呆了',
    '近距离看看这个无耳蒸盘的细节，三个台阶卡锅太稳了',
    '教你一锅多用的省事做法，一个蒸盘搞定全家早晚餐',
    '早上多睡十分钟的秘诀，全靠这个上汽超快的圆形蒸盘',
    '304不锈钢无涂层材质，直接接触食材给宝宝做辅食也安心',
    '以前蒸菜总怕盘子歪，换了这个阶梯蒸盘严丝合缝不晃动',
    '周末想吃清淡点少油烟，用它蒸一桌菜简单又健康',
    '别小看这一个银色小圆盘，洗菜沥水蒸菜样样都精通',
    '对比普通蒸架好太多了，密布蒸孔受热均匀还不积水',
    '家里 30 到 34 厘米的炒锅都能稳稳卡住，实用性拉满',
    '晚上回家不想大动干戈，摆上食材往锅上一放就能开饭',
    '自从买了这个蒸箱平替，我家以前那个大蒸锅彻底闲置了',
    '每天三餐都离不了的厨房好物，耐用好洗还不占地方',
]
for _h in _EXTRA_STEAMER_HOOKS:
    STEAMER_PRESETS.append({
        'hook': _h,
        'mid': [
            '往黑铁炒锅沿上一卡，蒸个{f}上汽特别快',
            '平时热{f}也是几分钟就透汽，鲜嫩松软不积水',
            '再来一盘{f}，原汁原味不串味，全家都爱吃',
            '三个台阶严丝合缝卡稳锅口，无耳设计好拿又好洗',
        ],
        'end': '密布蒸孔受热均匀，还能当沥水篮洗菜，厨房备一个真香',
    })


SUGARCANE_PRESETS = [{
    'hook': h,
    'mid': [
        '正手握住防滑手柄，顺着{f}从上往下一拉到底，厚硬外皮轻松脱落',
        '换{f}继续削，镂空导槽贴合果面不卡皮，不伤手也不浪费果肉',
        '再拿{f}试一下，锋利副刃一滑就过，节疤处也能顺畅削平',
        '削出来的{f}干干净净又多汁，几秒钟就能啃得痛痛快快',
    ],
    'end': '全不锈钢厚实耐用好冲洗，冬天家里吃甘蔗必备神器',
} for h in [
    '冬天爱吃甘蔗又怕削到手？试试这把带护槽的不锈钢甘蔗刀',
    '以前用菜刀砍甘蔗老崩飞还伤手，直到换了这把专业甘蔗削皮刀',
    '家里买整根甘蔗不会削？这把甘蔗刀一推一拉皮就掉下来了',
    '卖甘蔗大叔都在用的同款神刀，自己在家几秒削好一根',
    '看看这把全不锈钢甘蔗刀的护槽设计，削硬皮安全又省力',
    '给老人孩子削甘蔗，千万别再用危险大菜刀了',
    '今天开箱实测这把新款甘蔗刀，黑皮青皮甘蔗统统轻松拿下',
    '削甘蔗老是削得厚薄不均还卡刀？那是你没用对这把刀',
    '除了削甘蔗，拿它削菠萝削冬瓜也是一绝，一刀两用太值了',
    '近距离看看这拉丝不锈钢刀身和双铆钉护刃，厚实耐用不生锈',
] * 3]


def _build_typed_presets():
    """Build 30 distinct presets per (product, video_type) -> 180 sets/product, 540 total."""
    types = {
        '口播带货': ('姐妹们听我一句劝，', '真心好用不踩雷，家里常做饭的直接安排上！'),
        '达人开箱视频': ('今天开箱实测一个厨房好物，', '这波开箱完全没踩雷，顺手又耐用！'),
        '剧情种草': ('昨晚朋友来我家吃饭直接追着问链接，', '用过一次就再也回不去了，幸福感拉满！'),
        '使用教程': ('今天手把手教大家怎么用最顺手，', '按照这个手法用又快又省力，赶紧试试！'),
        '细节展示': ('把镜头拉近给你们看看它的做工细节，', '细节经得起放大看，居家品质之选！'),
        '功能演示': ('', '每天下厨都能用上，实用性真的拉满！'),
    }
    base_map = {'剪刀': SCISSOR_PRESETS, '削皮刀': PEELER_PRESETS, '蒸盘': STEAMER_PRESETS, '甘蔗刀': SUGARCANE_PRESETS}
    out = {}
    for prod, base_list in base_map.items():
        out[prod] = {}
        for vt, (pfx, end_tail) in types.items():
            vt_list = []
            for idx, item in enumerate(base_list[:30]):
                vt_list.append({
                    'hook': (pfx + item['hook']) if pfx else item['hook'],
                    'mid': list(item['mid']),
                    'end': item['end'] if idx % 2 == 0 else end_tail,
                })
            out[prod][vt] = vt_list
    return out


TYPED_PRESETS = _build_typed_presets()


def _product_key(job):
    s = ' '.join(str(job.get(k, '')) for k in ('产品', '产品名', '产品分类', '创意要求'))
    if '甘蔗' in s:
        return '甘蔗刀'
    if '剪' in s:
        return '剪刀'
    if '蒸' in s:
        return '蒸盘'
    return '削皮刀'


def _extract_ref_subtitles(batch, job):
    """Read already-extracted reference video subtitles if available."""
    batch = Path(batch)
    for name in ('原视频字幕_AI校稿.txt', '原视频字幕.txt'):
        p = batch / name
        if p.is_file():
            txt = p.read_text('utf-8').strip()
            if txt:
                return txt
    ref = job.get('参考视频')
    if ref and Path(ref).is_file():
        try:
            from audio_review import recognize
            rows, _ = recognize(Path(ref), batch / '原视频音频识别')
            txt = '，'.join(r['text'].strip() for r in rows if r.get('text', '').strip())
            if txt:
                (batch / '原视频字幕.txt').write_text(txt, encoding='utf-8')
                return txt
        except Exception:
            pass
    return ''


def _split_text(text, n):
    text = re.sub(r'\s+', '', str(text or '').strip())
    if not text or n <= 0:
        return [''] * max(1, n)
    parts = [p.strip() for p in re.split(r'[，。！？；,.!?;]+', text) if p.strip()]
    if len(parts) >= n:
        out = []
        base, rem = divmod(len(parts), n)
        idx = 0
        for i in range(n):
            take = base + (1 if i < rem else 0)
            out.append('，'.join(parts[idx:idx + take]))
            idx += take
        return out
    size = max(1, (len(text) + n - 1) // n)
    out = [text[i * size:(i + 1) * size] for i in range(n)]
    return [x or '' for x in out]


def _collect_items(job, prod):
    """Collect ALL mapped material images so none of the user's uploaded assets are left out."""
    mapped = [r for r in (job.get('图片映射') or []) if isinstance(r, dict) and r.get('角色') != '产品']
    defaults = {
        '剪刀': [('大鸡腿肉', 'chicken drumstick'), ('大把葱花', 'fresh green scallions'), ('鸡翅排骨', 'chicken wing bone')],
        '削皮刀': [('青梨', 'green pear'), ('西瓜', 'watermelon rind'), ('南瓜', 'orange pumpkin')],
        '蒸盘': [('清蒸鱼', 'steamed fish'), ('大包子', 'steamed buns'), ('玉米红薯', 'corn and sweet potato')],
    }[prod]
    if mapped:
        bone_names = ['大鸡腿', '猪排骨', '鸡翅根', '整鸡', '大鱼段', '羊排骨', '鸡爪']
        items = []
        for idx, r in enumerate(mapped):
            fb = defaults[idx % len(defaults)]
            pic_num = r.get('图片编号') or (idx + 2)
            raw_cn = str(r.get('名称') or fb[0])
            if '硬骨' in raw_cn:
                raw_cn = bone_names[idx % len(bone_names)]
            items.append((raw_cn, r.get('英文') or fb[1], pic_num))
        return items
    return [(cn, en, None) for cn, en in defaults]


_VIDEO_TYPE_PROFILES = {
    '口播带货': {
        'open_vis': 'Warm authentic home kitchen medium close-up. Friendly real adult narrator holds the complete product from <Picture 1> in a natural forehand grip toward the camera while speaking warmly and expressively (authentic lip-sync / lively presenter energy), exact original colors and structure preserved.',
        'close_vis': 'Warm natural medium-wide shot. Narrator holds ONLY the single complete reference product from <Picture 1> cleanly toward the camera with a genuine satisfied nod in the bright home kitchen, no food in frame.',
        'hook_prefix': ['姐妹们听我一句劝，', '家里做饭的真心别错过，', '听我的，厨房备菜一定要试试这个，'],
        'end_override': ['真心好用不踩雷，家里常做饭的直接安排上！', '实用又省心，买回家天天都用得上，闭眼冲！'],
    },
    '达人开箱视频': {
        'open_vis': 'Natural first-person lifestyle unboxing shot on a bright sunlit home table. Relaxed real-human hands open a plain kraft parcel box and lift out the complete product from <Picture 1> in a natural forehand grip, showing its crisp real texture, exact original colors and structure preserved.',
        'close_vis': 'Warm lifestyle handheld medium shot: hands hold ONLY the single complete reference product from <Picture 1> cleanly in natural daylight after testing, authentic creator recommendation vibe, no food in frame.',
        'hook_prefix': ['刚收到快递就迫不及待拆开给你们实测一下，', '今天开箱一个厨房超火的好物，', '刚拆箱拿到手质感就绝了，现场直接测给你们看，'],
        'end_override': ['开箱实测下来真的超出预期，居家厨房非常值得入手！', '这波开箱没踩雷，顺手又耐用，真心推荐给你们！'],
    },
    '剧情种草': {
        'open_vis': 'Warm relatable home-cooking lifestyle scene in a lived-in kitchen. Relaxed real-human hand picks up the complete product from <Picture 1> in a natural forehand grip to solve a busy dinner-prep moment, natural daylight and human warmth, exact original colors and structure preserved.',
        'close_vis': 'Cozy warm home kitchen wide shot: show ONLY the single complete reference product from <Picture 1> held cleanly with a relaxed everyday lifestyle feel, no food in frame.',
        'hook_prefix': ['昨晚朋友来家里吃饭，看到我用这个直接追着问链接，', '以前每次做饭都手忙脚乱，直到换了它才彻底省心，', '老公以前最怕进厨房，用了这个居然主动帮我备菜了，'],
        'end_override': ['真不是夸张，用过一次就再也回不去了！', '难怪家里人天天夸，这才是真正提升幸福感的厨房好物！'],
    },
    '使用教程': {
        'open_vis': 'Clear, bright step-by-step instructional close-up in a home kitchen. Relaxed real-human hand demonstrates the exact natural forehand grip on the complete product from <Picture 1> clearly for viewers to follow, exact original colors and structure preserved.',
        'close_vis': 'Clean instructional wide shot: show ONLY the single complete reference product from <Picture 1> held cleanly in the bright kitchen as a clear summary, no food in frame.',
        'hook_prefix': ['很多人买回去不知道怎么用最顺手，今天手把手教大家，', '用对手法效率直接翻倍，第一步先看怎么正手握，', '超简单的正确用法来了，三步教你轻松上手，'],
        'end_override': ['按照这个手法用又快又省力，学会了赶紧在家试试吧！', '是不是特别简单顺手？日常做饭照着这样用准没错！'],
    },
    '细节展示': {
        'open_vis': 'Crisp, realistic macro detail close-up in natural kitchen daylight, slowly highlighting the exact craftsmanship, clean edges, and solid build of the complete product from <Picture 1> held in a relaxed forehand grip, exact original colors and structure preserved.',
        'close_vis': 'Clean, crisp wide product display: show ONLY the single complete reference product from <Picture 1> held cleanly in natural daylight to showcase its full proportions and finish, no food in frame.',
        'hook_prefix': ['近距离看看它的做工细节，厚实度一眼就能看出来，', '好不好用看细节就知道，先带大家细看它的结构设计，', '把镜头拉近给你们看看这质感，细节做得真扎实，'],
        'end_override': ['细节经得起放大看，实测一样能打，居家品质之选！', '从做工到实测都在线，用着踏实又顺手！'],
    },
    '功能演示': {
        'open_vis': 'Warm natural opening close-up in the home kitchen. Relaxed real-human hand uses a natural forehand grip holding the complete product from <Picture 1> cleanly, authentic everyday lighting, exact original colors and structure preserved.',
        'close_vis': 'Warm natural wide shot, full product display: show ONLY the single complete reference product from <Picture 1> held cleanly in the same lived-in home kitchen, no food in frame, exact original proportions and colors preserved.',
        'hook_prefix': [''],
        'end_override': [],
    },
}


def _type_profile(job):
    vtype = str(job.get('视频类型') or '功能演示').strip()
    return vtype, _VIDEO_TYPE_PROFILES.get(vtype, _VIDEO_TYPE_PROFILES['功能演示'])


_CROWD_FISSION_OPENERS = {
    '剪刀': [
        '每天下班七点才到家、想二十分钟搞定晚饭的上班族注意了，',
        '家里有老人带娃、剁骨头怕震到楼下邻居的家庭注意了，',
        '经常给宝宝剪辅食肉块、最怕菜板生熟混用串味的宝妈注意了，',
        '周末爱在家做硬菜、每次剁鸡剁排骨都手腕酸的姐妹注意了，',
        '租房厨房台面小、连大砧板都放不下的打工人注意了，',
    ],
    '削皮刀': [
        '每天早上赶着出门、给家人削水果老削断皮的上班族注意了，',
        '家里小孩每天要吃果泥苹果、削皮老浪费一半果肉的宝妈注意了，',
        '周末爱炖汤削南瓜冬瓜、每次削硬皮都怕划伤手的姐妹注意了，',
        '给爸妈买厨房工具、就怕买到卡顿费劲老款削皮器的注意了，',
        '租房独居想吃点清爽果蔬、嫌大水果刀太占地方的注意了，',
    ],
    '蒸盘': [
        '家里只有一口普通炒锅、又不想花几百块买大蒸锅占地方的注意了，',
        '每天早上多睡十分钟、七点半就得给娃做好营养早饭的宝妈注意了，',
        '租房厨房就一个灶台、想同时蒸海鲜热菜又怕串味的打工人注意了，',
        '平时给宝宝做辅食、最怕不锈钢带涂层不安全的家长注意了，',
        '家里 30 到 34 厘米炒锅闲着、想一秒变身大蒸箱的家庭注意了，',
    ],
}


def _build_vo_for_items(preset, items, job=None, rng=None, pool=None):
    rng = rng or secrets.SystemRandom()
    _vtype, prof = _type_profile(job or {})
    prod = _product_key(job or {})
    crowd_pool = _CROWD_FISSION_OPENERS.get(prod, [])
    # Crowd fission opener (进得宽+收得急) rotates with video-type prefix
    if crowd_pool and rng.random() < 0.7:
        opener = rng.choice(crowd_pool)
        hook = opener + preset['hook']
    else:
        prefix = rng.choice(prof['hook_prefix']) if prof.get('hook_prefix') else ''
        hook = (prefix + preset['hook']) if prefix else preset['hook']
    lines = [hook]
    mids = list(preset['mid'])
    if pool and len(items) > len(mids):
        extras = [m for p in pool if p is not preset for m in p['mid'] if m not in mids]
        rng.shuffle(extras)
        mids.extend(extras)
    used = set()
    for idx, (cn, _en, _pic) in enumerate(items):
        tpl = mids[idx] if idx < len(mids) else f'再拿{cn}试一下，顺手利落一步到位'
        line = tpl.format(f=cn)
        if line in used:
            line = f'接着换{cn}，同样干净利落不费劲'
        used.add(line)
        lines.append(line)
    end_line = rng.choice(prof['end_override']) if prof.get('end_override') else preset['end']
    lines.append(end_line)
    return lines


def _action_visual(prod, item_en, pic_num, has_ref):
    pic_ref = f' from <Picture {pic_num}>' if (pic_num and not has_ref) else ''
    if prod == '剪刀':
        return f'Warm realistic medium close-up in the home kitchen. Both hands hold the food and scissors cleanly in mid-air above the counter/bowl (NEVER place or lay the scissors down on the table or cutting board, NEVER chop like a knife): left hand holds the real {item_en}{pic_ref} steadily, right hand holds ONLY the handle of the scissors from <Picture 1> in a natural forehand grip, opens the two metal blades wide around the {item_en}, and squeezes so the two sharp scissor blades shear and close cleanly through it, slicing it in half so the cut piece drops immediately (NEVER press/snap with fingers, NEVER cut empty air, NEVER cut twice).'
    if prod == '蒸盘':
        return f'Clean quick-cut transition straight into a steady medium shot in a bright home kitchen (NO hands lifting or placing the tray). On an empty stove sits ONLY one single-handled matte-black iron frying wok (strictly matching <Picture 2>), with the ONLY ONE handleless round silver perforated disc tray from <Picture 1> (smooth circular rim with ZERO side handles or ears) ALREADY hanging flat and flush on the black wok rim (exact 3-stepped fit as <Picture 2>, ZERO gap); generous portions of {item_en}{pic_ref} are clearly visible and piled neatly directly on top of the bare perforated silver tray with rich white steam rising.'
    return f'Warm realistic medium close-up in the lived-in home kitchen. Left hand steadies the {item_en}{pic_ref}; relaxed real-human right hand uses a natural forehand grip on the peeler from <Picture 1>, pulling ONE clean top-to-bottom downward stroke with the top transverse blade to separate a thin peel strip while keeping the small eye cutouts and narrow enclosed smile cutout unchanged.'


def _pick_non_repeating_preset(batch, prod, preset_pool, rng):
    """Pick a random preset that was not used in the previous batch for this product."""
    state_file = Path(batch).parent / '.last_preset.json'
    last_idx = None
    try:
        import json
        if state_file.is_file():
            last_idx = json.loads(state_file.read_text('utf-8')).get(prod)
    except Exception:
        last_idx = None
    candidates = [i for i in range(len(preset_pool)) if i != last_idx] or list(range(len(preset_pool)))
    chosen_idx = rng.choice(candidates)
    try:
        import json
        data = json.loads(state_file.read_text('utf-8')) if state_file.is_file() else {}
        data[prod] = chosen_idx
        state_file.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    except Exception:
        pass
    return preset_pool[chosen_idx]


def build_plan(batch, job):
    """Build a complete ready-to-render plan locally without calling DeepSeek."""
    rng = secrets.SystemRandom()
    prod = _product_key(job)
    provider = job.get('视频生成渠道', 'RunningHub')
    silent = bool(job.get('无音频模式', False))
    has_ref = bool(job.get('参考视频'))
    items = _collect_items(job, prod)
    # 1 opening + 1 shot per uploaded material image + 1 closing (all uploaded materials covered!)
    n_shots = 2 + len(items)

    if provider in ('豆包API', '豆包网页登录'):
        req = int(job.get('指定秒数') or 14)
        total = min(15, max(4, req))
    else:
        if job.get('指定秒数'):
            total = min(30, max(12, int(job['指定秒数'])))
        else:
            total = rng.choice([20, 22, 24, 25, 26, 28])

    # Cap shots if total seconds is very short so every shot is at least 2s
    max_shots = max(2, total // 2)
    if n_shots > max_shots:
        n_shots = max_shots
    base, rem = divmod(total, n_shots)
    spans = [base + (1 if i < rem else 0) for i in range(n_shots)]

    vtype, prof = _type_profile(job)
    preset_pool = TYPED_PRESETS.get(prod, {}).get(vtype) or {'剪刀': SCISSOR_PRESETS, '削皮刀': PEELER_PRESETS, '蒸盘': STEAMER_PRESETS}[prod]
    preset = _pick_non_repeating_preset(batch, f'{prod}_{vtype}', preset_pool, rng)
    if silent:
        vo_lines = [''] * n_shots
    elif has_ref:
        ref_sub = _extract_ref_subtitles(batch, job)
        vo_lines = _split_text(ref_sub, n_shots) if ref_sub else _split_text('，'.join(_build_vo_for_items(preset, items, job, rng, preset_pool)), n_shots)
    else:
        raw_lines = _build_vo_for_items(preset, items, job, rng, preset_pool)
        vo_lines = raw_lines if len(raw_lines) == n_shots else _split_text('，'.join(raw_lines), n_shots)

    bg = (
        'Warm, authentic, lived-in home kitchen matching the reference video frames, natural daylight, genuine human warmth, relaxed real-human hands, natural smartphone look, NO subtitles, NO grid borders, NO watermarks.'
        if has_ref
        else rng.choice(_HUMAN_BG_POOL)
    )

    shots = []
    cursor = 0
    for i, span in enumerate(spans):
        if i == 0:
            vis = prof['open_vis']
        elif i == n_shots - 1:
            vis = prof['close_vis']
        else:
            item_cn, item_en, pic_num = items[(i - 1) % len(items)]
            vis = _action_visual(prod, item_en, pic_num, has_ref)
        shots.append({
            'start': cursor,
            'end': cursor + span,
            'visual': vis,
            'voiceover': vo_lines[i] if i < len(vo_lines) else '',
        })
        cursor += span

    return {
        'duration': int(cursor),
        'background': bg,
        'hook': '' if silent else (vo_lines[0] if vo_lines else preset['hook']),
        'rationale': f'本地固定随机词库直出（免DeepSeek）· {prod} · {vtype} · 覆盖全部{len(items)}张素材 · {"复刻原字幕" if has_ref else "纯图8套随机词库"} · {cursor}秒',
        'shots': shots,
    }


def build_longform_plan(batch, job, lengths):
    """Build a multi-segment Seed 2.0 plan locally (2, 3, ... segments) without DeepSeek."""
    rng = secrets.SystemRandom()
    prod = _product_key(job)
    silent = bool(job.get('无音频模式', False))
    has_ref = bool(job.get('参考视频'))
    items = _collect_items(job, prod)

    seg_shot_counts = [4 if sec >= 12 else (3 if sec >= 8 else 2) for sec in lengths]
    total_shots = sum(seg_shot_counts)

    vtype, prof = _type_profile(job)
    preset_pool = TYPED_PRESETS.get(prod, {}).get(vtype) or {'剪刀': SCISSOR_PRESETS, '削皮刀': PEELER_PRESETS, '蒸盘': STEAMER_PRESETS}[prod]
    preset = _pick_non_repeating_preset(batch, f'{prod}_{vtype}', preset_pool, rng)
    if silent:
        all_vo = [''] * total_shots
    elif has_ref:
        ref_sub = _extract_ref_subtitles(batch, job)
        all_vo = _split_text(ref_sub, total_shots) if ref_sub else _split_text('，'.join(_build_vo_for_items(preset, items, job, rng, preset_pool)), total_shots)
    else:
        all_vo = _split_text('，'.join(_build_vo_for_items(preset, items, job, rng, preset_pool)), total_shots)

    bg = (
        'Warm, authentic, lived-in home kitchen matching the reference video frames, natural daylight, genuine human warmth, relaxed real-human hands, natural smartphone look, NO subtitles, NO grid borders, NO watermarks.'
        if has_ref
        else rng.choice(_HUMAN_BG_POOL)
    )

    segments = []
    vo_idx = 0
    item_cursor = 0
    for seg_i, (seg_sec, n_shots) in enumerate(zip(lengths, seg_shot_counts)):
        base, rem = divmod(seg_sec, n_shots)
        spans = [base + (1 if j < rem else 0) for j in range(n_shots)]
        shots = []
        cursor = 0
        is_first_seg = (seg_i == 0)
        is_last_seg = (seg_i == len(lengths) - 1)
        for j, span in enumerate(spans):
            if is_first_seg and j == 0:
                vis = prof['open_vis']
            elif is_last_seg and j == n_shots - 1:
                vis = prof['close_vis']
            else:
                item_cn, item_en, pic_num = items[item_cursor % len(items)]
                item_cursor += 1
                vis = _action_visual(prod, item_en, pic_num, has_ref)
            shots.append({
                'start': cursor,
                'end': cursor + span,
                'visual': vis,
                'voiceover': all_vo[vo_idx] if vo_idx < len(all_vo) else '',
            })
            cursor += span
            vo_idx += 1
        segments.append({
            'duration': int(cursor),
            'background': bg,
            'hook': ('' if silent else (shots[0]['voiceover'] or preset['hook'])) if is_first_seg else '承接上一段，不另设开场（策划说明，不朗读）',
            'rationale': f'本地多段直出（免DeepSeek）· 第{seg_i + 1}/{len(lengths)}段 · {prod} · {cursor}秒',
            'shots': shots,
        })
    return {'segments': segments}
