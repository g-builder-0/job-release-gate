"""Users with roles, and request helpers, for the Slice 4 tests. All data is synthetic."""

from django.contrib.auth.models import Group
from django.test import Client

from accounts.models import User
from shop.models import ApprovedAlternate, AssemblyFamily, Component

AS_OF_QUERY = "?as_of=2027-01-04"


def signed_in(name, *roles):
    user = User.objects.create_user(name)
    for role in roles:
        user.groups.add(Group.objects.get(name=role))
    client = Client()
    client.force_login(user)
    return client


def post(client, url, data=None):
    return client.post(url, data or {}, content_type="application/json")


def request_substitute(buyer, job="J-80", line=3, substitute="OL-10", reason="OL-5 is short."):
    return post(buyer, f"/api/substitutions/{AS_OF_QUERY}", {
        "job_number": job, "line_number": line, "substitute": substitute, "reason": reason,
    })


def decide(client, request_id, action, reason="Checked against the drawing."):
    return post(client, f"/api/substitutions/{request_id}/{action}/{AS_OF_QUERY}",
                {"reason": reason})


def verdict(client, job="J-80"):
    return client.get(f"/api/jobs/{job}/verdict/{AS_OF_QUERY}").json()["job"]


def alternate(original, substitute, family_code="CP"):
    return ApprovedAlternate.objects.create(
        part=Component.objects.get(part_number=original),
        substitute=Component.objects.get(part_number=substitute),
        family=AssemblyFamily.objects.get(code=family_code),
        approved_by="Synthetic engineer",
        rationale="Synthetic approval for a test.",
    )
