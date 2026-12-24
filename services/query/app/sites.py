"""Sites: footage sources that watch the same place (OMNI-1404, D-75).

A site is a group of cameras, or of uploaded videos, that see one scene from different places, with a hand-set
**overlap** in [0, 1] for each pair of members (1 = the same view, 0 = unrelated; a pair not given is 0). Reports
across cameras (OMNI-1405) rank evidence with it: Algorithm 6's spatial term is 1 on the report's own member, the
overlap on another member of its site, 0 outside the site.

A site holds one kind of member, so its members share one clock: cameras, the frames' wall-clock time; videos,
seconds from the start plus the member's `offset_s` (0 when the views start together). A source is in at most one
site. Members are named by their **position** in the site (1, 2, ...), in the order they were given; overlaps are
given between positions.

Admins set sites up through this API (no editor page this slice); operators, analysts and admins read them (a
manual incident picks a site and a member).
"""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from omnisight_common import Domain, Role
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import require_role
from app.models import Camera, Site, SiteMember, SiteOverlap, User, Video

router = APIRouter(prefix="/sites", tags=["sites"])

READERS = (Role.OPERATOR, Role.ANALYST, Role.ADMIN)
SITE_NOT_FOUND_MESSAGE = "site not found"
MEMBER_NOT_FOUND_MESSAGE = "no member at that position"
NAME_TAKEN_MESSAGE = "a site with that name exists"
ALREADY_IN_SITE_MESSAGE = "already a member of a site"
CAMERA_OFFSET_MESSAGE = "a camera has no offset: its frames carry their own time"
# Members of one site, at most: enough for any scene; a pair table stays small.
MAX_MEMBERS = 16


class MemberIn(BaseModel):
    camera_id: int | None = None
    video_id: int | None = None
    offset_s: float = 0.0

    @model_validator(mode="after")
    def _one_source(self) -> "MemberIn":
        if (self.camera_id is None) == (self.video_id is None):
            raise ValueError("give a camera_id or a video_id, not both")
        if self.camera_id is not None and self.offset_s != 0:
            raise ValueError(CAMERA_OFFSET_MESSAGE)
        return self


class OverlapIn(BaseModel):
    """The overlap between the members at positions `a` and `b` (1-based, in the order the members were given)."""

    a: int = Field(ge=1)
    b: int = Field(ge=1)
    overlap: float = Field(ge=0, le=1)


class SiteIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    kind: str = Field(pattern="^(camera|video)$")
    domain: Domain
    description: str | None = Field(default=None, max_length=2_000)
    members: list[MemberIn] = Field(min_length=2, max_length=MAX_MEMBERS)
    overlaps: list[OverlapIn] = []

    @model_validator(mode="after")
    def _consistent(self) -> "SiteIn":
        field = "camera_id" if self.kind == "camera" else "video_id"
        if any(getattr(m, field) is None for m in self.members):
            raise ValueError(f"a {self.kind} site holds {self.kind}s only")
        ids = [getattr(m, field) for m in self.members]
        if len(set(ids)) != len(ids):
            raise ValueError("a source is listed twice")
        _check_pairs(self.overlaps, len(self.members))
        return self


class OverlapsIn(BaseModel):
    overlaps: list[OverlapIn]


class OffsetIn(BaseModel):
    offset_s: float


class MemberOut(BaseModel):
    position: int
    camera_id: int | None
    video_id: int | None
    name: str
    offset_s: float


class OverlapOut(BaseModel):
    a: int
    b: int
    overlap: float


class SiteOut(BaseModel):
    id: int
    name: str
    kind: str
    domain: Domain
    description: str | None
    members: list[MemberOut]
    overlaps: list[OverlapOut]


def _check_pairs(overlaps: list[OverlapIn], count: int) -> None:
    seen = set()
    for o in overlaps:
        if o.a == o.b:
            raise ValueError("an overlap is between two different members")
        if max(o.a, o.b) > count:
            raise ValueError(f"no member at position {max(o.a, o.b)}")
        pair = (min(o.a, o.b), max(o.a, o.b))
        if pair in seen:
            raise ValueError(f"the pair {pair[0]}-{pair[1]} is given twice")
        seen.add(pair)


def _members(db: Session, site_id: int) -> list[SiteMember]:
    return list(db.scalars(select(SiteMember).where(SiteMember.site_id == site_id).order_by(SiteMember.position)))


def _set_overlaps(db: Session, members: list[SiteMember], overlaps: list[OverlapIn]) -> None:
    """Replace the site's pairs with `overlaps`, stored once per pair with the lower member id first."""
    by_position = {m.position: m for m in members}
    ids = [m.id for m in members]
    db.execute(delete(SiteOverlap).where(SiteOverlap.member_a_id.in_(ids)))
    for o in overlaps:
        a, b = sorted((by_position[o.a].id, by_position[o.b].id))
        db.add(SiteOverlap(member_a_id=a, member_b_id=b, overlap=o.overlap))


def create_site(db: Session, data: SiteIn) -> Site:
    """Store a site, its members and its overlaps; raises 409 if the name is taken or a source is in a site. The
    caller commits. Used by `POST /sites` and by `scripts/wts_sites.py`."""
    if db.scalar(select(Site.id).where(Site.name == data.name)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, NAME_TAKEN_MESSAGE)
    model = Camera if data.kind == "camera" else Video
    field = SiteMember.camera_id if data.kind == "camera" else SiteMember.video_id
    for m in data.members:
        source_id = m.camera_id if data.kind == "camera" else m.video_id
        if db.get(model, source_id) is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"{data.kind} {source_id} not found")
        if db.scalar(select(SiteMember.id).where(field == source_id)) is not None:
            raise HTTPException(status.HTTP_409_CONFLICT, f"{data.kind} {source_id} is {ALREADY_IN_SITE_MESSAGE}")
    site = Site(name=data.name, kind=data.kind, domain=data.domain, description=data.description)
    db.add(site)
    db.flush()
    members = [
        SiteMember(site_id=site.id, camera_id=m.camera_id, video_id=m.video_id, position=i, offset_s=m.offset_s)
        for i, m in enumerate(data.members, start=1)
    ]
    db.add_all(members)
    db.flush()
    _set_overlaps(db, members, data.overlaps)
    db.flush()
    return site


def site_out(db: Session, site: Site) -> SiteOut:
    members = _members(db, site.id)
    position = {m.id: m.position for m in members}
    names: dict[tuple[str, int], str] = {}
    cams = [m.camera_id for m in members if m.camera_id is not None]
    vids = [m.video_id for m in members if m.video_id is not None]
    if cams:
        names |= {("c", i): n for i, n in db.execute(select(Camera.id, Camera.name).where(Camera.id.in_(cams)))}
    if vids:
        names |= {("v", i): n for i, n in db.execute(select(Video.id, Video.filename).where(Video.id.in_(vids)))}
    pairs = db.scalars(select(SiteOverlap).where(SiteOverlap.member_a_id.in_(list(position)))).all()
    return SiteOut(
        id=site.id, name=site.name, kind=site.kind, domain=site.domain, description=site.description,
        members=[
            MemberOut(
                position=m.position, camera_id=m.camera_id, video_id=m.video_id, offset_s=m.offset_s,
                name=names[("c", m.camera_id)] if m.camera_id is not None else names[("v", m.video_id)],
            )
            for m in members
        ],
        overlaps=sorted(
            (OverlapOut(a=min(position[p.member_a_id], position[p.member_b_id]),
                        b=max(position[p.member_a_id], position[p.member_b_id]), overlap=p.overlap)
             for p in pairs),
            key=lambda o: (o.a, o.b),
        ),
    )


def _site(db: Session, site_id: int) -> Site:
    site = db.get(Site, site_id)
    if site is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, SITE_NOT_FOUND_MESSAGE)
    return site


@router.get("", response_model=list[SiteOut])
def list_sites(db: Session = Depends(get_db), _: User = Depends(require_role(*READERS))) -> list[SiteOut]:
    return [site_out(db, s) for s in db.scalars(select(Site).order_by(Site.id))]


@router.get("/{site_id}", response_model=SiteOut)
def get_site(site_id: int, db: Session = Depends(get_db), _: User = Depends(require_role(*READERS))) -> SiteOut:
    return site_out(db, _site(db, site_id))


@router.post("", response_model=SiteOut, status_code=status.HTTP_201_CREATED)
def post_site(data: SiteIn, db: Session = Depends(get_db), _: User = Depends(require_role(Role.ADMIN))) -> SiteOut:
    site = create_site(db, data)
    db.commit()
    return site_out(db, site)


@router.put("/{site_id}/overlaps", response_model=SiteOut)
def put_overlaps(
    site_id: int, data: OverlapsIn, db: Session = Depends(get_db), _: User = Depends(require_role(Role.ADMIN))
) -> SiteOut:
    """Replace every overlap of the site; a pair left out is 0."""
    site = _site(db, site_id)
    members = _members(db, site.id)
    try:
        _check_pairs(data.overlaps, len(members))
    except ValueError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(e)) from e
    _set_overlaps(db, members, data.overlaps)
    db.commit()
    return site_out(db, site)


@router.patch("/{site_id}/members/{position}", response_model=SiteOut)
def patch_member(
    site_id: int, position: int, data: OffsetIn, db: Session = Depends(get_db),
    _: User = Depends(require_role(Role.ADMIN)),
) -> SiteOut:
    """Set a video member's offset on the site's clock (site time = the video's own seconds + offset_s)."""
    site = _site(db, site_id)
    member = db.scalar(select(SiteMember).where(SiteMember.site_id == site.id, SiteMember.position == position))
    if member is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, MEMBER_NOT_FOUND_MESSAGE)
    if member.camera_id is not None and data.offset_s != 0:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, CAMERA_OFFSET_MESSAGE)
    member.offset_s = data.offset_s
    db.commit()
    return site_out(db, site)


@router.delete("/{site_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_site(site_id: int, db: Session = Depends(get_db), _: User = Depends(require_role(Role.ADMIN))) -> Response:
    db.delete(_site(db, site_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
