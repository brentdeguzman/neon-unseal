
from pathlib import Path
import re

path = Path("index.html")
source = path.read_text(encoding="utf-8-sig")
html = source

def replace(pattern, replacement, optional=False):
    global html
    html, count = re.subn(
        pattern, lambda m: replacement,
        html, count=1
    )
    if count != 1 and not optional:
        raise RuntimeError(
            "Update stopped: cannot locate " + pattern
        )

# Restore missing state declarations.
replace(
    r"const\s+isFitted\s*=\s*\(\s*\)\s*=>\s*true\s*;"
    r"[\s\S]*?(?=function\s+bone\s*\()",
    """
const isFitted = () => true;
const profiles = {};
let poseBase = new Map();
let presentationAt = 0;
let juriOriginal = [];
let juriPose = 0;
"""
)

# Remove obsolete import-cancellation reference.
replace(
    r"if\s*\(\s*!files\.length\s*\)\s*\{\s*"
    r"selectingJuri\s*=\s*false\s*;\s*return\s*;?\s*\}",
    "if (!files.length) return;",
    optional=True
)

# Replace the rectangular vault with a coarse
# geometry-derived, closed voxel shell.
shell = r"""
function shellSpec() {
    const cached = shellSpec.cache;
    if (cached && cached.avatar === avatar &&
        cached.pose === juriPose) return cached.spec;

    avatar.updateMatrixWorld(true);
    avatar.traverse(o => {
        if (o.isSkinnedMesh) o.skeleton.update();
    });

    const box = new T.Box3().setFromObject(avatar, true);
    const size = box.getSize(v());
    const step = 0.34;
    const pad = 0.10;
    const origin = box.min.clone()
        .addScalar(-2 * step - pad);

    const counts = size.toArray().map(
        n => Math.ceil((n + 2 * pad) / step) + 4
    );
    const [X, Y, Z] = counts;
    const total = X * Y * Z;
    const solid = new Uint8Array(total);

    const at = (x,y,z) => x + X * (y + Y*z);
    const xyz = i => [
        i % X,
        Math.floor(i/X) % Y,
        Math.floor(i/(X*Y))
    ];
    const valid = p => p.every(
        (n,k) => n >= 0 && n < counts[k]
    );

    const directions = [
        [1,0,0],[-1,0,0],
        [0,1,0],[0,-1,0],
        [0,0,1],[0,0,-1]
    ];

    function neighbors(i) {
        const p = xyz(i);
        return directions.map(d =>
            p.map((n,k) => n+d[k])
        ).filter(valid).map(q => at(...q));
    }

    const base = origin.toArray();
    const p = v();

    // Conservatively enclose every model triangle,
    // including clothing, accessories and limbs.
    avatar.traverse(mesh => {
        if (!mesh.isMesh ||
            !mesh.geometry?.attributes?.position) return;

        const g = mesh.geometry;
        const a = g.attributes.position;
        const positions = new Float32Array(a.count*3);

        for (let i=0; i<a.count; i++) {
            if (mesh.getVertexPosition) {
                mesh.getVertexPosition(i,p);
            } else {
                p.fromBufferAttribute(a,i);
            }
            p.applyMatrix4(mesh.matrixWorld);
            positions.set([p.x,p.y,p.z],i*3);
        }

        const index = g.index;
        const length = index ? index.count : a.count;

        for (let i=0; i+2<length; i+=3) {
            const ia = (index ? index.getX(i) : i)*3;
            const ib = (index ? index.getX(i+1) : i+1)*3;
            const ic = (index ? index.getX(i+2) : i+2)*3;

            const lo = [], hi = [];

            for (let k=0;k<3;k++) {
                const mn = Math.min(
                    positions[ia+k],
                    positions[ib+k],
                    positions[ic+k]
                );
                const mx = Math.max(
                    positions[ia+k],
                    positions[ib+k],
                    positions[ic+k]
                );

                lo[k] = clamp(Math.floor(
                    (mn-pad-base[k])/step + 1e-7
                ),0,counts[k]-1);

                hi[k] = clamp(Math.floor(
                    (mx+pad-base[k])/step + 1e-7
                ),0,counts[k]-1);
            }

            for(let z=lo[2];z<=hi[2];z++)
            for(let y=lo[1];y<=hi[1];y++)
            for(let x=lo[0];x<=hi[0];x++)
                solid[at(x,y,z)] = 1;
        }
    });

    if (!solid.some(Boolean))
        throw Error("Unable to build model enclosure.");

    function components() {
        const seen = new Uint8Array(total);
        const groups = [];

        for(let i=0;i<total;i++) {
            if(!solid[i] || seen[i]) continue;
            const q=[i];
            seen[i]=1;
            for(let j=0;j<q.length;j++) {
                for(const n of neighbors(q[j])) {
                    if(solid[n] && !seen[n]) {
                        seen[n]=1;
                        q.push(n);
                    }
                }
            }
            groups.push(q);
        }
        return groups;
    }

    // Connect detached accessories to the main shell.
    let groups=components();
    while(groups.length>1) {
        groups.sort((a,b)=>b.length-a.length);
        let best=Infinity, A, B;

        for(const i of groups[0])
        for(const j of groups[1]) {
            const a=xyz(i), b=xyz(j);
            const d=a.reduce(
                (s,n,k)=>s+Math.abs(n-b[k]),0
            );
            if(d<best) {
                best=d; A=a; B=b;
            }
        }

        for(let k=0;k<3;k++) {
            while(A[k]!==B[k]) {
                A[k]+=Math.sign(B[k]-A[k]);
                solid[at(...A)]=1;
            }
        }
        groups=components();
    }

    // Fill internal cavities.
    function fillCavities() {
        const seen=new Uint8Array(total);
        const q=[];

        for(let i=0;i<total;i++) {
            const p=xyz(i);
            if(!solid[i] && p.some(
                (n,k)=>n===0 || n===counts[k]-1
            )) {
                seen[i]=1;
                q.push(i);
            }
        }

        for(let i=0;i<q.length;i++) {
            for(const n of neighbors(q[i])) {
                if(!solid[n] && !seen[n]) {
                    seen[n]=1;
                    q.push(n);
                }
            }
        }

        let changed=false;
        for(let i=0;i<total;i++) {
            if(!solid[i] && !seen[i]) {
                solid[i]=1;
                changed=true;
            }
        }
        return changed;
    }

    fillCavities();

    // Repair ambiguous diagonal contacts so puzzle
    // edges remain connected and fully enclosed.
    function disconnected(mask) {
        if(!mask) return false;
        let seen=mask & -mask;
        while(true) {
            let next=seen;
            for(let k=0;k<8;k++) {
                if(seen & (1<<k)) {
                    for(const bit of [1,2,4])
                        next |= mask & (1<<(k^bit));
                }
            }
            if(next===seen) return seen!==mask;
            seen=next;
        }
    }

    const bad=Array.from({length:256},(_,m)=>{
        if(disconnected(m) ||
           disconnected(255^m)) return true;

        for(const axis of [1,2,4])
        for(const side of [0,axis]) {
            const b=[1,2,4].filter(n=>n!==axis);
            const q=[
                side,side|b[0],side|b[1],
                side|b[0]|b[1]
            ].map(k=>Boolean(m & (1<<k)));

            if(q[0]===q[3] && q[1]===q[2] &&
               q[0]!==q[1]) return true;
        }
        return false;
    });

    let changed;
    do {
        changed=false;
        for(let z=0;z<Z-1;z++)
        for(let y=0;y<Y-1;y++)
        for(let x=0;x<X-1;x++) {
            const ids=Array.from({length:8},(_,k)=>
                at(x+(k&1),y+((k>>1)&1),z+((k>>2)&1))
            );

            const mask=ids.reduce(
                (m,i,k)=>m|(solid[i]?(1<<k):0),0
            );

            if(bad[mask]) {
                for(const i of ids) {
                    if(!solid[i]) {
                        solid[i]=1;
                        changed=true;
                    }
                }
            }
        }
        if(fillCavities()) changed=true;
    } while(changed);

    const bounds=new T.Box3();
    for(let i=0;i<total;i++) {
        if(!solid[i]) continue;
        const p=xyz(i);
        bounds.expandByPoint(v(...p).multiplyScalar(step)
            .add(origin));
        bounds.expandByPoint(v(...p.map(n=>n+1))
            .multiplyScalar(step).add(origin));
    }

    const spec={
        origin,step,counts,solid,at,xyz,valid,
        center:bounds.getCenter(v()),
        half:bounds.getSize(v()).multiplyScalar(.5)
    };

    shellSpec.cache={avatar,pose:juriPose,spec};
    return spec;
}

function vaultTopology(spec) {
    const {solid,at,xyz,valid}=spec;
    const map=new Map(),coords=[],faces=[];
    const normals=new Map();

    function node(p,axis,side) {
        const key=p.join(",");
        if(!map.has(key)) {
            map.set(key,coords.length);
            coords.push(p);
            normals.set(key,v());
        }
        const n=normals.get(key);
        n.setComponent(
            axis,n.getComponent(axis)+(side?1:-1)
        );
        return map.get(key);
    }

    for(let i=0;i<solid.length;i++) {
        if(!solid[i]) continue;
        const c=xyz(i);

        for(let axis=0;axis<3;axis++)
        for(const side of [0,1]) {
            const neighbor=c.slice();
            neighbor[axis]+=side?1:-1;

            if(valid(neighbor) &&
               solid[at(...neighbor)]) continue;

            const u=(axis+1)%3,w=(axis+2)%3;
            const ids=[[0,0],[1,0],[1,1],[0,1]]
                .map(([a,b])=>{
                    const p=c.slice();
                    p[axis]+=side;
                    p[u]+=a;
                    p[w]+=b;
                    return node(p,axis,side);
                });

            if(!side) ids.reverse();
            faces.push({
                ids,axis,side,i:c[u],j:c[w]
            });
        }
    }

    const edgeCounts=new Map();
    for(const f of faces) {
        for(let k=0;k<4;k++) {
            const a=f.ids[k],b=f.ids[(k+1)%4];
            const key=a<b?a+":"+b:b+":"+a;
            edgeCounts.set(key,
                (edgeCounts.get(key)||0)+1);
        }
    }

    if([...edgeCounts.values()].some(n=>n!==2))
        throw Error("Shell topology is not closed.");

    spec.normals=normals;
    return {coords,faces};
}

function vaultPoint(spec,coord) {
    const p=v(...coord).multiplyScalar(spec.step)
        .add(spec.origin);
    const normal=spec.normals.get(coord.join(",")).clone();

    if(normal.lengthSq()<0.0001)
        normal.copy(p).sub(spec.center);

    return {p,normal:normal.normalize()};
}

"""

replace(
    r"function\s+shellSpec\s*\(\s*\)\s*\{"
    r"[\s\S]*?(?=function\s+makeShellCell\s*\()",
    shell
)

replace(
    r"vaultTopology\s*\(\s*spec\.counts\s*\)",
    "vaultTopology(spec)"
)

# Victory showcase.
victory = r"""
function win() {
    mode='win';
    presentationAt=clock;
    keys.clear();
    score+=Math.floor(time)*10+lives*500;
    record();
    fanfare();
    $('status').textContent='STAGE CLEARED';

    setTimeout(()=>{
        if(mode!=='win') return;

        field.visible=false;
        actors.visible=false;
        avatar.visible=true;
        avatar.updateMatrixWorld(true);

        const box=new T.Box3().setFromObject(avatar,true);
        vaultCenter.copy(box.getCenter(v()));
        vaultHalf.copy(box.getSize(v()).multiplyScalar(.5));

        yaw=.25;
        pitch=.06;
        follow=true;
        drag=null;
        $('camera').textContent='Camera: Follow';

        modal(
            '<div class="small">★ STAGE CLEAR ★</div>'+
            '<h1>Guardian <em>freed!</em></h1>'+
            '<p id="winnerName"></p>'+
            '<p>'+clear+' / '+cells.length+' seals shattered<br>'+
            'Final score: <b>'+score.toLocaleString()+'</b></p>'+
            '<button class="primary" id="again">PLAY AGAIN</button>'+
            '<button id="winnerHome">MAIN MENU</button>'+
            '<p class="note">Drag to rotate · Scroll to zoom. '+
            'Use Camera to toggle automatic rotation.</p>'
        );

        $('winnerName').textContent=chosen.name;
        $('again').onclick=start;
        $('winnerHome').onclick=home;
        fitVaultCamera();

    },1500);
}

"""

replace(
    r"function\s+win\s*\(\s*\)\s*\{"
    r"[\s\S]*?(?=function\s+lose\s*\()",
    victory
)

replace(
    r"""if\s*\(\s*mode\s*===\s*['"]win['"]\s*\)\s*\{"""
    r"\s*yaw\s*\+=\s*dt\s*\*\s*0?\.38\s*;?"
    r"\s*return\s*;?\s*\}",
    "if(mode==='win'){if(follow&&!drag)yaw+=dt*.28;return;}"
)

# Unobstructed, responsive victory layout.
css = """
/* Guardian Showcase v0.16.1 */
#game {
    --results-width: clamp(235px, 28vw, 310px);
}

.overlay[data-screen="win"] {
    background: transparent;
    backdrop-filter: none;
    pointer-events: none;
    place-items: center start;
    padding: 18px;
}

.overlay[data-screen="win"] .modal {
    width: var(--results-width);
    max-width: 100%;
    padding: 18px;
    pointer-events: auto;
}

.overlay[data-screen="win"] h1 {
    font-size: 32px;
}

#game:has(#overlay[data-screen="win"]:not(.hidden)) .main {
    grid-template-columns: minmax(0,1fr);
    grid-template-rows: minmax(0,1fr);
}

#game:has(#overlay[data-screen="win"]:not(.hidden)) .sidebar,
#game:has(#overlay[data-screen="win"]:not(.hidden)) #touch,
#game:has(#overlay[data-screen="win"]:not(.hidden)) .topHud {
    display: none;
}

#game:has(#overlay[data-screen="win"]:not(.hidden)) #view {
    left: calc(var(--results-width) + 36px);
}

@media(max-width:700px) {
    .overlay[data-screen="win"] {
        place-items: end center;
        padding: 10px;
    }
    .overlay[data-screen="win"] .modal {
        width: 100%;
        padding: 10px;
        max-height: 45%;
    }
    .overlay[data-screen="win"] h1 {
        font-size: 22px;
        margin: 4px 0;
    }
    .overlay[data-screen="win"] p {
        font-size: 12px;
        margin: 4px 0;
    }
    .overlay[data-screen="win"] button {
        padding: 6px;
        margin-top: 5px;
    }
    #game:has(#overlay[data-screen="win"]:not(.hidden)) #view {
        left: 0;
        bottom: 46%;
    }
}
"""

replace(r"</style>", css + "\n</style>")

# Update version labels.
html = re.sub(
    r"\bv0\.16(?![\d.])",
    lambda m:m.group(0)+".1",
    html,
    flags=re.IGNORECASE
)

# Preserve the working original.
Path("index.html.bak").write_text(
    source,encoding="utf-8"
)
path.write_text(html,encoding="utf-8")

print("Successfully updated to v0.16.1.")
print("Original saved as index.html.bak.")
print("Character assets were not modified.")
