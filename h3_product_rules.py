"""Fixed peeler topology constraints for new H3 creative jobs."""
VERSION="wide-head-peeler-v6"
RULES='H3固定削皮器结构约束 v5（仅削皮）：\nProduct identity comes only from <Picture 1>: ONE handle matching <Picture 1>, ONE original wide rigid metal head, original top transverse blade, two small eye cutouts and one narrow enclosed smile-shaped cutout. Strictly preserve the exact original cutout sizes, proportions and silhouette from <Picture 1> in every shot (never enlarge or widen the eyes or smile cutout). Keep a consistent three-quarter view, with the full head and blade contact visible. Hands grip only the handle and stabilize the food clear of the stroke.\nPeeling: use ONLY the original top transverse blade. Touch intact skin, pull one short stroke at normal speed, separate one thin strip at the blade, then lift. Keep the exposed track. Eye cutouts and smile cutout remain above the food and never cut or carry peel. The tool stays rigid and unchanged throughout.\nDemonstrate ONLY fruit and vegetable peeling with the top transverse blade.\n'
def applies(guide):
    return "peeler" in guide.lower() and "smile" in guide.lower()

# Motion must preserve topology, not merely match the general silhouette.
RULES += """
Rigid blade and peel path constraints v6:
The top blade assembly is a straight rigid transverse metal bar with its original two end rivets. Preserve its straight edges, fixed spacing, thickness and original blade slot; never turn it into a wavy, scalloped, serrated, elastic or doubled blade. Preserve the actual smile opening from Picture 1, not an imagined generic smile.
For each produce shot use one locked camera angle and one short peeling stroke only. Stabilize the produce on the countertop with the other hand. Keep the metal head at a stable orientation without twisting, rolling or rotating during contact. Fast pacing comes from clean cuts BETWEEN completed short strokes, never sped-up or complicated tool motion.
Only the straight top cutting edge contacts skin. A single thin peel separates at that cutting edge and falls outside and away from the flat metal face. Peel must NEVER thread through, emerge from, or remain lodged in the eye holes or smile opening. The opening outlines remain fully visible and unchanged. Stop the stroke before the peel crosses any face cutout.
Closing: an adult holds the original handle still in a stable front or slight three-quarter view; no rolling product reveal, no contact with fruit, no bottle or opening action anywhere in the video.
"""

def blocking_issues(report):
    """Only explicit, evidenced defects block acceptance; uncertain reports stay reviewable."""
    terms=('变形','波浪','锯齿','穿孔','穿过','孔洞改变','结构漂移','刀刃弯曲','重复刀刃','接触中断','开瓶动作')
    return [x for x in report.get('issues',[]) if x.get('confidence') in ('high','medium')
            and str(x.get('evidence','')).strip()
            and any(t in str(x.get('problem','')) for t in terms)]
