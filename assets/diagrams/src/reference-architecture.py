#!/usr/bin/env python3
"""
Generate assets/diagrams/home/reference-architecture.svg

One environment of the platform, drawn end to end: delivery path, guest
cluster control plane, request path (L4 -> L7 -> Pod), egress, observability,
storage and the on-prem layer underneath. Every box links to the case on this
site that worked on that component, so the diagram doubles as an index.

The SVG reads the site's --dg-* tokens, so it follows light/dark like the
other inlined diagrams. Links are root-relative because baseHref is "/".

    python3 assets/diagrams/src/reference-architecture.py
"""
from pathlib import Path
from xml.sax.saxutils import escape

W, H = 1200, 860
OUT = Path(__file__).resolve().parents[1] / "home" / "reference-architecture.svg"

parts = []
badge_no = [0]


def node(x, y, w, h, title, sub="", href=None, kind="", num=True):
    """kind: '' neutral, 'accent' current path, 'legacy' pre-migration path, 'ext' external."""
    cls = "n" + (f" n-{kind}" if kind else "")
    g = []
    g.append(f'<rect class="{cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="8"/>')
    ty = y + (h / 2 + 5 if not sub else h / 2 - 3)
    g.append(f'<text class="t" x="{x + 14}" y="{ty:.0f}">{escape(title)}</text>')
    if sub:
        g.append(f'<text class="s" x="{x + 14}" y="{ty + 18:.0f}">{escape(sub)}</text>')
    if href and num:
        badge_no[0] += 1
        n = badge_no[0]
        cx, cy = x + w - 14, y + 14
        g.append(f'<circle class="b" cx="{cx}" cy="{cy}" r="10"/>')
        g.append(f'<text class="bt" x="{cx}" y="{cy + 4}" text-anchor="middle">{n}</text>')
    body = "".join(g)
    if href:
        parts.append(f'<a class="ref-link" href="{href}"><title>{escape(title)} — 관련 사례 보기</title>{body}</a>')
    else:
        parts.append(f"<g>{body}</g>")


def zone(x, y, w, h, label, note="", dashed=False):
    d = ' stroke-dasharray="6 5"' if dashed else ""
    parts.append(f'<rect class="z" x="{x}" y="{y}" width="{w}" height="{h}" rx="12"{d}/>')
    parts.append(f'<text class="zl" x="{x + 16}" y="{y + 24}">{escape(label)}</text>')
    if note:
        parts.append(f'<text class="zn" x="{x + 16 + len(label) * 8.6 + 12:.0f}" y="{y + 24}">{escape(note)}</text>')


def arrow(points, kind="", label=None, lx=None, ly=None, anchor="start"):
    cls = "e" + (f" e-{kind}" if kind else "")
    d = "M" + " L".join(f"{px},{py}" for px, py in points)
    marker = "url(#ah-acc)" if kind == "accent" else "url(#ah)"
    parts.append(f'<path class="{cls}" d="{d}" marker-end="{marker}"/>')
    if label:
        parts.append(f'<text class="el" x="{lx}" y="{ly}" text-anchor="{anchor}">{escape(label)}</text>')


# ------------------------------------------------------------------ zones
zone(20, 20, 1160, 128, "DELIVERY · CONTROL", "변경은 Git에서 시작하고, 클러스터는 Supervisor가 만든다")
zone(20, 176, 212, 448, "CLIENT 경로")
zone(252, 176, 928, 448, "GUEST CLUSTER", "Shared · Workload 게스트 클러스터 (환경당 2~4개)")
zone(20, 652, 1160, 128, "ON-PREM INFRASTRUCTURE", "vSphere 8 · 환경마다 별도로 존재")

# ------------------------------------------------------------- delivery row
node(40, 62, 160, 64, "GitLab", "매니페스트 · values", "/projects/gitops-infrastructure-migration/")
node(228, 62, 170, 64, "Argo CD", "sync · ownership 이관", "/troubleshooting/argocd-resource-ownership/")
node(426, 62, 170, 64, "Sealed Secrets", "키 백업 · 복구 시험", "/projects/sealed-secret-recovery/")
node(624, 62, 180, 64, "Harbor", "이미지 · 재배포 후 복구", "/projects/harbor-ha-replication/")
node(832, 62, 328, 64, "Supervisor Cluster · VKS", "Cluster API로 게스트 생성 · 인증서 · VIP", "/troubleshooting/supervisor-certificate-renewal/", kind="accent")
arrow([(200, 94), (226, 94)], label=None)

# ------------------------------------------------------------- client column
node(40, 212, 172, 58, "업무 클라이언트", "DMZ / 내부망", kind="ext", num=False)
node(40, 300, 172, 58, "DNS", "VIP 레코드 · 서버 전환", "/projects/vks-dns-migration/")
node(40, 388, 172, 74, "AVI Service Engine", "L4 VIP · 네트워크 영역별", "/projects/avi-ako-ingress-migration/", kind="accent")
node(40, 494, 172, 58, "방화벽 · 대외기관", "고정 SNAT IP 등록", "/troubleshooting/egress-source-ip-path/", kind="ext")
arrow([(126, 270), (126, 298)])
arrow([(126, 358), (126, 386)])

# ------------------------------------------------------ guest: control row
CY = 212
node(272, CY, 166, 64, "kube-apiserver", "etcd SAN · control plane", "/troubleshooting/guest-cluster-api-etcd-san-mismatch/")
node(456, CY, 196, 64, "Admission Guardrail", "VAP(CEL) · RBAC · Quota", "/practices/#admission-guardrails", kind="accent")
node(670, CY, 150, 64, "AKO", "Ingress → AVI VS", "/projects/avi-ako-ingress-migration/", num=False)
node(838, CY, 150, 64, "CoreDNS", "DR 전달 경로", "/projects/custom-dns-dr-failover/")
node(1006, CY, 156, 64, "Autoscaler", "CA · PVC binding race", "/troubleshooting/autoscaler-pvc-binding-race/")
arrow([(438, 244), (454, 244)])

# ------------------------------------------------------- guest: data path
DY = 330
node(272, DY, 186, 70, "Contour · Envoy", "L7 · HTTPProxy (전환 전)", "/projects/ingress-observability-extension/", kind="legacy")
node(500, DY, 150, 70, "Service", "ClusterIP / NodePort", None)
node(690, DY, 200, 70, "Pod · Worker Node", "containerd · mount 순서", "/troubleshooting/containerd-filesystem-startup-order/", kind="accent")
node(930, DY, 232, 70, "Antrea Egress", "Namespace별 고정 Source IP", "/projects/antrea-stable-egress/", kind="accent")

# request path: AVI -> Envoy (legacy) -> Service, AVI -> Service (current)
arrow([(212, 410), (270, 410)], kind="legacy")
arrow([(458, 365), (498, 365)], kind="legacy")
arrow([(212, 444), (236, 444), (236, 424), (575, 424), (575, 402)], kind="accent",
      label="현재: AKO Virtual Service → Service 직결", lx=300, ly=442)
arrow([(650, 365), (688, 365)], kind="accent")
arrow([(890, 365), (928, 365)], kind="accent")
# egress out to firewall
arrow([(1046, 400), (1046, 606), (126, 606), (126, 554)], kind="accent",
      label="egress: 고정 SNAT IP로 외부 기관 접근", lx=560, ly=600, anchor="middle")
# AKO programs AVI
arrow([(745, 276), (745, 302), (222, 302), (222, 386)], label="AKO가 AVI에 Virtual Service · VIP 생성", lx=560, ly=296, anchor="middle")

# ------------------------------------------------- guest: ops row
OY = 470
node(272, OY, 200, 70, "Prometheus", "Pushgateway · FQDN 지표", "/tools/httpproxy-fqdn-exporter/")
node(492, OY, 180, 70, "운영 CLI · k8s-do", "노드 접속 · 진단 표준화", "/tools/k8s-do/")
node(692, OY, 200, 70, "vSphere CSI · PV", "attach · 노드 프로비저닝", "/troubleshooting/pv-attachment-node-provisioning/")
arrow([(790, 470), (790, 402)], label=None)

# ---------------------------------------------------- delivery -> cluster
arrow([(313, 126), (313, 158), (355, 158), (355, 210)], label="sync", lx=322, ly=154)
arrow([(714, 126), (714, 164), (829, 164), (829, 328)], label="image pull", lx=724, ly=160)
arrow([(996, 126), (996, 210)], kind="accent", label="게스트 생성 · 업그레이드", lx=1006, ly=166)

# ---------------------------------------------------------------- infra row
IY = 694
node(40, IY, 200, 64, "vSphere 8 · ESXi", "7개 격리 환경", "/projects/enterprise-multitenant-kubernetes-platform/")
node(260, IY, 220, 64, "NSX ALB Controller", "SE 패킷 버퍼 · 헬스체크", "/troubleshooting/avi-packet-buffer/")
node(500, IY, 200, 64, "Dell PowerStore", "PV 롤백 자료 수집", "/tools/pv-rollback-backup/")
node(720, IY, 210, 64, "MinIO · NAS (SFTP)", "AVI 백업 경로", "/projects/sftp-backup/")
node(950, IY, 210, 64, "DHCP · VIP 대역", "임대 갱신 시점 예측", "/tools/dhcp-lease-remain/")
arrow([(790, 540), (790, 640), (600, 640), (600, 692)], label="볼륨", lx=608, ly=636)

# -------------------------------------------------------------- legend
LY = 812
parts.append(f'<line class="e e-accent" x1="40" y1="{LY}" x2="80" y2="{LY}"/><text class="lg" x="88" y="{LY + 4}">현재 요청·egress 경로</text>')
parts.append(f'<line class="e e-legacy" x1="270" y1="{LY}" x2="310" y2="{LY}"/><text class="lg" x="318" y="{LY + 4}">전환 전 경로 (HTTPProxy)</text>')
parts.append(f'<line class="e" x1="530" y1="{LY}" x2="570" y2="{LY}"/><text class="lg" x="578" y="{LY + 4}">제어 · 배포 흐름</text>')
parts.append(f'<circle class="b" cx="740" cy="{LY}" r="10"/><text class="bt" x="740" y="{LY + 4}" text-anchor="middle">n</text><text class="lg" x="756" y="{LY + 4}">번호가 있는 박스는 누르면 관련 사례로 이동</text>')
parts.append(f'<text class="lg" x="40" y="{LY + 32}">공개본이라 실제 IP·FQDN·클러스터 이름은 넣지 않았습니다. 7개 환경 모두 이 구성을 각각 따로 가집니다.</text>')

STYLE = """
.z{fill:var(--dg-wash-1,rgba(15,23,42,.02));stroke:var(--dg-border,#CBD5E1);stroke-width:1}
.zl{font:600 12px var(--mono,ui-monospace,monospace);letter-spacing:.08em;fill:var(--dg-muted,#5B6879)}
.zn{font:400 12px var(--sans,sans-serif);fill:var(--dg-muted,#5B6879)}
.n{fill:var(--dg-surface,#fff);stroke:var(--dg-border,#CBD5E1);stroke-width:1.2}
.n-accent{fill:var(--dg-accent-fill,#E6F2F1);stroke:var(--dg-accent,#0F766E);stroke-width:1.5}
.n-legacy{fill:var(--dg-legacy-fill,#F1F5F9);stroke:var(--dg-legacy,#8494A6);stroke-dasharray:5 4}
.n-ext{fill:var(--dg-surface-2,#F1F5F9);stroke:var(--dg-border,#CBD5E1)}
.t{font:600 14px var(--sans,sans-serif);fill:var(--dg-text,#0F172A)}
.s{font:400 12px var(--sans,sans-serif);fill:var(--dg-muted,#5B6879)}
.n-accent~.t{fill:var(--dg-accent-text,#0B5651)}
.b{fill:var(--dg-surface,#fff);stroke:var(--dg-accent,#0F766E);stroke-width:1.2}
.bt{font:600 11px var(--mono,ui-monospace,monospace);fill:var(--dg-accent,#0F766E)}
.e{fill:none;stroke:var(--dg-line,#7C8CA0);stroke-width:1.4}
.e-accent{stroke:var(--dg-accent,#0F766E);stroke-width:2}
.e-legacy{stroke:var(--dg-legacy,#8494A6);stroke-dasharray:6 5}
.el{font:500 11.5px var(--sans,sans-serif);fill:var(--dg-muted,#5B6879)}
.lg{font:400 12.5px var(--sans,sans-serif);fill:var(--dg-muted,#5B6879)}
.ref-link{cursor:pointer}
.ref-link:hover .n,.ref-link:focus-visible .n{stroke:var(--dg-accent,#0F766E);stroke-width:2.4}
.ref-link:hover .t,.ref-link:focus-visible .t{fill:var(--dg-accent,#0F766E);text-decoration:underline}
.ref-link:hover .b{fill:var(--dg-accent,#0F766E)}
.ref-link:hover .bt{fill:var(--dg-surface,#fff)}
"""

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" class="ref-arch-svg" font-family="var(--sans, sans-serif)">
<defs>
<marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="var(--dg-line,#7C8CA0)"/></marker>
<marker id="ah-acc" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="var(--dg-accent,#0F766E)"/></marker>
<style>{STYLE}</style>
</defs>
{chr(10).join(parts)}
</svg>
'''
OUT.write_text(svg, encoding="utf-8")
print(f"wrote {OUT} ({badge_no[0]} linked components)")
