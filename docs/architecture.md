> The original project baseline, kept as written. Later decisions are in the
> [decision log](decisions.md), which wins where the two differ.

# Location Sharing App
## Project Architecture & AI Collaboration Document

**Document Version:** 1.0  
**Project Stage:** Initial Architecture & Database Setup  
**Backend:** Python + FastAPI  
**Database:** PostgreSQL  
**Initial Frontend:** React Web Application  
**Future Mobile App:** React Native  
**Initial Communication:** HTTP Polling  
**Future Real-Time Communication:** WebSockets

---

# 1. Project Overview

We are building a lightweight location-sharing application where users can create or join groups and share their live locations with other members of those groups.

The application should allow a user to belong to multiple groups while maintaining independent location-sharing permissions for each group.

For example:

- A user belongs to Group A and Group B.
- Location sharing is enabled in Group A.
- Location sharing is disabled in Group B.
- Members of Group A can see the user's location.
- Members of Group B cannot see the user's location.

The application must enforce these permissions on the backend rather than trusting the frontend to filter or restrict location data.

The primary objective is to build a functional, secure and lightweight location-sharing system with a clean architecture that can evolve from polling to WebSockets.

# 2. Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, FastAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Initial Frontend | React |
| Future Mobile Frontend | React Native |
| Initial Communication | HTTP Polling |
| Future Communication | WebSockets |
| Development Approach | Incremental, AI-assisted implementation |

The initial web application will simulate location updates so that we can develop and test the backend without requiring an actual mobile device or native GPS integration.

The mobile application will be introduced later.

# 3. Core Architecture Principles

These are the fundamental decisions that should guide the entire implementation.

### 3.1 Client and Backend Responsibilities

The client is responsible for:

- Obtaining the user's current location.
- Monitoring location changes.
- Sending location readings to the backend.
- Displaying locations received from the backend.

The backend is responsible for:

- Authenticating users.
- Verifying group memberships.
- Checking location-sharing permissions.
- Determining which groups should receive a location update.
- Saving location data.
- Returning authorized location information.
- Broadcasting updates to the appropriate groups in the future.

**Core principle: The client provides data. The backend enforces rules.**

The client should not decide which groups are authorized to receive a location update.

### 3.2 Group-Specific Location Sharing

Location-sharing permission belongs to a user's group membership, not globally to the user.

A user can enable location sharing in one group and disable it in another.

Therefore, a single global location record per user is insufficient for our requirements.

Location data must be associated with a specific group membership.

### 3.3 Backend-Driven Distribution

The mobile client should obtain one GPS reading and submit one location update request.

The backend should resolve the user's active memberships and distribute the location only to memberships where sharing is enabled.

The client must not submit arbitrary user IDs or membership IDs as proof of authorization.

### 3.4 Incremental Architecture

We will initially implement HTTP polling.

We will introduce WebSockets after the basic application works correctly.

The frontend should communicate through clean API contracts so that the communication mechanism can evolve without requiring a major redesign of the application.

# 4. Database Architecture

PostgreSQL will be our primary data store.

The initial database design should support users, groups, group memberships and group-specific latest locations.

## 4.1 Users

Represents registered application users.

Proposed fields:

- id: Primary key.
- name: User's display name.
- email: Unique email address.
- created_at: Account creation timestamp.

Authentication-related fields or relationships can be added when the authentication approach is finalized.

## 4.2 Groups

Represents a group created by a user.

Proposed fields:

- id: Primary key.
- name: Group name.
- created_by: Foreign key referencing users.id.
- created_at: Group creation timestamp.

A group can contain multiple users.

## 4.3 Group Members

This is an important relationship table.

A user can belong to multiple groups, and a group can contain multiple users.

This creates a many-to-many relationship between users and groups.

Proposed fields:

- id: Primary key.
- group_id: Foreign key referencing groups.id.
- user_id: Foreign key referencing users.id.
- role: owner, admin or member.
- status: pending, active or removed.
- location_sharing_enabled: Boolean, default TRUE.
- joined_at: Membership creation or joining timestamp.

Important constraints:

- A user should not have duplicate membership records in the same group.
- Add UNIQUE(group_id, user_id).
- Group membership and location-sharing permission are separate concepts.

A user can remain an active group member while location sharing is disabled.

## 4.4 Latest Locations

This table stores the latest known location for each group membership.

Proposed fields:

- id: Primary key.
- group_member_id: Unique foreign key referencing group_members.id.
- latitude: Location latitude.
- longitude: Location longitude.
- accuracy: GPS accuracy estimate.
- captured_at: Timestamp when the location was captured.
- received_at: Timestamp when the backend received the location.

Important design decision:

The group_member_id should be unique in this table.

This means each membership can have at most one latest location record.

A user who shares their location with three groups may have three separate location records, one for each eligible membership.

This duplication is intentional because location visibility is independently controlled for each group.

# 5. Location-Sharing Permission Lifecycle

Location sharing is controlled independently for each membership.

### When sharing is enabled:

1. The user enables location sharing for a particular group.
2. The backend updates the corresponding group_members record.
3. The next fresh location reading can be stored for that membership.
4. Group members can retrieve the latest location.

### When sharing is disabled:

1. The backend updates location_sharing_enabled to FALSE.
2. Future location updates must not be stored for that membership.
3. Location queries must exclude that membership.
4. Location broadcasts must stop for that group.
5. The existing latest location record should be deleted to prevent stale location access.

When sharing is enabled again, wait for a fresh location reading rather than automatically exposing the previous location.

# 6. Location Update Architecture

The location update process should be backend-driven.

Consider a user belonging to three groups:

| Group | Sharing |
|---|---|
| Group A | Enabled |
| Group B | Enabled |
| Group C | Disabled |

The mobile application obtains one location reading.

Example:

```json
{
  "latitude": 24.8607,
  "longitude": 67.0011,
  "accuracy": 8
}
```

The client submits this information through one authenticated API request.

The backend then:

1. Identifies the authenticated user.
2. Fetches their active group memberships.
3. Checks location_sharing_enabled for each membership.
4. Updates the latest location for eligible memberships.
5. Ignores memberships where sharing is disabled.

The backend does not trust group or membership identifiers supplied by the client.

Each location update must be authorized using the authenticated user's identity and database relationships.

# 7. Initial API Structure

These are proposed API contracts, not finalized implementation requirements.

### User and Group Management

- POST /groups — Create a group.
- GET /groups — Retrieve groups belonging to the authenticated user.
- GET /groups/{group_id} — Retrieve group information.
- POST /groups/{group_id}/members — Add or invite a member.
- DELETE /groups/{group_id}/members/{user_id} — Remove a member.

### Location Management

- POST /locations/me — Submit the authenticated user's latest location.
- GET /groups/{group_id}/locations — Retrieve authorized locations for a group.
- PATCH /groups/{group_id}/me/location-sharing — Enable or disable location sharing for the authenticated user's membership.

### Development and Simulation

We may introduce a development-only endpoint to simulate GPS updates.

For example:

- POST /dev/locations/{user_id}

This endpoint must only exist in a controlled development environment and must never become an unauthenticated production endpoint.

The final API structure should be reviewed before implementation.

# 8. Location Retrieval: Polling

Initially, the React web application will retrieve group locations using HTTP polling.

The frontend can request the latest group locations every five seconds.

Example flow:

1. User opens a group dashboard.
2. React requests the group's locations.
3. FastAPI authenticates the request.
4. FastAPI verifies that the requester is an active member of that group.
5. Backend retrieves locations belonging to active members with sharing enabled.
6. React updates the displayed locations.
7. The process repeats after the polling interval.

The frontend must never be able to retrieve locations from a group simply by knowing its group ID.

The backend must verify membership on every protected request.

# 9. Location Movement Detection

The intended mobile behavior is movement-based location updates.

Initial design:

- Obtain location readings through the device's location provider.
- Compare the current reading against the last successfully submitted reading.
- Submit an update when movement reaches approximately 15 metres.

Important considerations:

- Compare against the last successfully submitted location, not merely the previous raw GPS reading.
- GPS accuracy should be considered when evaluating movement.
- GPS drift can create false movement readings.
- A reading with poor accuracy may need to be ignored.
- The initial accuracy and distance thresholds are provisional and should be tuned using actual device observations.

For the first backend implementation, location readings can be submitted manually or simulated.

Native background location functionality is a later mobile development concern.

# 10. Future WebSocket Architecture

WebSockets will be introduced after the polling-based system is working correctly.

The intended architecture:

1. Clients establish authenticated WebSocket connections with FastAPI.
2. Backend associates connections with authenticated users and their authorized groups.
3. A user submits a location update.
4. Backend checks sharing permissions.
5. Backend stores the latest location.
6. Backend broadcasts the update only to eligible group connections.

The backend must handle:

- Authentication during connection establishment.
- Group-level authorization.
- Membership removal.
- Sharing permission changes.
- Disconnected clients.
- Reconnection.
- Fetching the latest database snapshot after reconnecting.

WebSocket messages are not a permanent source of truth.

PostgreSQL remains the source of truth for the latest location. A reconnecting client can retrieve a fresh snapshot instead of relying on receiving every historical update.

# 11. Security Requirements

Security must be considered throughout the implementation.

Essential rules:

- Authenticate users before allowing protected operations.
- Derive user identity from a verified authentication token or session.
- Never trust user_id or group_member_id supplied by the client for authorization.
- Verify active membership before accessing group information or locations.
- Enforce location-sharing permissions on the backend.
- Prevent access to locations belonging to other groups.
- Revoke access when a membership is removed.
- Apply the same authorization rules to future WebSocket connections and broadcasts.
- Keep development-only endpoints inaccessible in production.

# 12. Implementation Roadmap

Implementation should happen incrementally.

### Phase 1 — Database Foundation

- Create PostgreSQL database.
- Establish SQLAlchemy integration.
- Design and create initial tables.
- Define foreign keys, uniqueness constraints and relationships.
- Verify the schema.

### Phase 2 — Backend Foundation

- Configure FastAPI project structure.
- Configure database sessions.
- Implement basic models and database operations.
- Establish API contracts.

### Phase 3 — Groups and Memberships

- Create groups.
- Retrieve groups.
- Add and remove members.
- Enforce membership permissions.

### Phase 4 — Location Management

- Submit location updates.
- Resolve active memberships.
- Apply group-specific sharing permissions.
- Store latest locations.
- Retrieve authorized group locations.
- Implement sharing enable/disable behavior.

### Phase 5 — Web Testing

- Build a basic React dashboard.
- Simulate multiple users.
- Simulate GPS updates.
- Test group-specific visibility.
- Test polling.

### Phase 6 — Real-Time Communication

- Introduce WebSockets.
- Implement authorized group broadcasting.
- Implement reconnection and snapshot synchronization.

### Phase 7 — Mobile Application

- Introduce React Native.
- Integrate native location services.
- Implement background location updates.
- Handle platform-specific permissions and background execution.

# 13. AI Collaboration Instructions

You are assisting with the architecture and incremental implementation of this application.

Follow these instructions throughout the project.

### A. Preserve Architectural Context

Treat this document as the current architectural baseline.

Do not casually replace established decisions or introduce a different architecture without explaining why.

If a proposed change affects existing decisions, explain the tradeoffs first.

### B. Work Incrementally

Do not attempt to build the entire application in one response.

Work on one logical component at a time.

For example:

- First database setup.
- Then database schema.
- Then SQLAlchemy models.
- Then group operations.
- Then location management.

### C. Explain Before Implementing

Before generating substantial code:

1. Explain the problem being solved.
2. Explain which component is responsible.
3. Explain the relevant database relationships or API contracts.
4. Explain important edge cases.
5. Propose the implementation.
6. Wait for discussion or approval when the change is architecturally significant.

### D. Preserve the Developer's Involvement

Do not make this a code-generation-only workflow.

The developer wants to participate in:

- Architectural decisions.
- Database design.
- API design.
- Deriving edge cases.
- Reviewing implementation.
- Understanding data flow.
- Testing assumptions.
- Debugging and verification.

Encourage reasoning and explain important implementation decisions instead of simply providing finished code.

### E. Avoid Unnecessary Complexity

Do not introduce infrastructure or patterns before they are needed.

Examples:

- Do not introduce WebSockets during the initial polling implementation.
- Do not introduce message queues without a demonstrated requirement.
- Do not build a complex location history system when the initial requirement is latest-location storage.
- Do not introduce unnecessary abstractions.
- Keep the system lightweight.

### F. Maintain a Decision Log

When a significant architectural decision is made:

- Record the decision.
- Explain why it was selected.
- Mention alternatives when relevant.
- Identify any unresolved questions.

Do not silently change previous decisions.

### G. Review Existing Code Before Modifying It

Before implementation:

- Inspect the existing repository structure.
- Understand existing dependencies.
- Identify reusable code.
- Avoid overwriting existing configuration.
- Explain the intended file changes.

Do not assume the repository is empty.

### H. Verify Every Implementation Step

After implementing a component:

- Explain how it works.
- Identify expected behavior.
- Suggest meaningful tests.
- Verify edge cases.
- Check whether the implementation respects the architecture.

Never claim something is working without appropriate verification.

---

# 14. Current Architectural Decisions and Open Questions

## Decisions Already Established

1. FastAPI and PostgreSQL will be used for the backend.
2. React web application will be used for initial development and testing.
3. React Native will be introduced later.
4. HTTP polling will be the initial location retrieval mechanism.
5. WebSockets will be introduced later for real-time updates.
6. Users can belong to multiple groups.
7. Location sharing is controlled independently per group membership.
8. Latest location records are associated with group_member_id.
9. One GPS reading should produce one client API request.
10. Backend resolves eligible memberships and handles location distribution.
11. Backend is responsible for authentication, authorization and permission enforcement.
12. Latest location is the primary requirement; historical location tracking is not part of the initial scope.
13. Background GPS integration is a later mobile implementation task.

## Decisions Still Requiring Discussion

1. Authentication strategy and implementation.
2. Group invitation and membership approval workflow.
3. Exact membership status lifecycle.
4. Group owner/admin permissions.
5. Location data retention and deletion policy.
6. Whether users can pause sharing temporarily or only enable/disable it.
7. Exact GPS accuracy and movement thresholds.
8. Whether additional location metadata such as speed and heading is needed.
9. WebSocket connection management and deployment considerations.

Do not assume these unresolved decisions are already finalized.

# 15. Immediate Next Objective

**We are currently starting with Phase 1: Database Foundation.**

The immediate objective is to:

1. Inspect the existing development environment and repository.
2. Establish a PostgreSQL database.
3. Design the initial relational schema.
4. Review tables, relationships, constraints and indexes.
5. Create the database schema.
6. Verify that the schema behaves as expected.

Do not jump directly into implementing all backend endpoints.

Start by discussing the PostgreSQL setup and database design. Explain the proposed schema and its relationships before making changes.

The goal is to build a working system while ensuring the developer understands the architecture and can independently reason about its behavior.
