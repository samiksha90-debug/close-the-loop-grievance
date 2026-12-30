BEGIN;

-- 1. Automatically maintain updated_at timestamps.
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;


-- Apply updated_at automation to tables that contain this column.
CREATE TRIGGER trg_citizen_accounts_updated_at
BEFORE UPDATE ON citizen_accounts
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TRIGGER trg_staff_accounts_updated_at
BEFORE UPDATE ON staff_accounts
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TRIGGER trg_districts_updated_at
BEFORE UPDATE ON districts
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TRIGGER trg_departments_updated_at
BEFORE UPDATE ON departments
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TRIGGER trg_institutions_updated_at
BEFORE UPDATE ON institutions
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TRIGGER trg_designations_updated_at
BEFORE UPDATE ON designations
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TRIGGER trg_officer_profiles_updated_at
BEFORE UPDATE ON officer_profiles
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TRIGGER trg_grievance_categories_updated_at
BEFORE UPDATE ON grievance_categories
FOR EACH ROW EXECUTE FUNCTION set_updated_at();


-- 2. Enforce valid grievance status transitions.
CREATE OR REPLACE FUNCTION validate_grievance_status_transition()
RETURNS TRIGGER AS $$
BEGIN
    -- No transition is required if the status is unchanged.
    IF NEW.status = OLD.status THEN
        RETURN NEW;
    END IF;

    -- SUBMITTED can move to review or rejection.
    IF OLD.status = 'SUBMITTED'
       AND NEW.status NOT IN ('UNDER_REVIEW', 'REJECTED') THEN
        RAISE EXCEPTION 'Invalid transition from SUBMITTED to %', NEW.status;
    END IF;

    -- UNDER_REVIEW can move to progress or rejection.
    IF OLD.status = 'UNDER_REVIEW'
       AND NEW.status NOT IN ('IN_PROGRESS', 'REJECTED') THEN
        RAISE EXCEPTION 'Invalid transition from UNDER_REVIEW to %', NEW.status;
    END IF;

    -- IN_PROGRESS can move to resolution or rejection.
    IF OLD.status = 'IN_PROGRESS'
       AND NEW.status NOT IN ('RESOLUTION_SUBMITTED', 'REJECTED') THEN
        RAISE EXCEPTION 'Invalid transition from IN_PROGRESS to %', NEW.status;
    END IF;

    -- Citizen can accept or dispute a submitted resolution.
    IF OLD.status = 'RESOLUTION_SUBMITTED'
       AND NEW.status NOT IN ('CLOSED', 'DISPUTED') THEN
        RAISE EXCEPTION 'Invalid transition from RESOLUTION_SUBMITTED to %', NEW.status;
    END IF;

    -- A disputed grievance can return to progress or receive a new resolution.
    IF OLD.status = 'DISPUTED'
       AND NEW.status NOT IN ('IN_PROGRESS', 'RESOLUTION_SUBMITTED') THEN
        RAISE EXCEPTION 'Invalid transition from DISPUTED to %', NEW.status;
    END IF;

    -- CLOSED and REJECTED are terminal states.
    IF OLD.status IN ('CLOSED', 'REJECTED') THEN
        RAISE EXCEPTION 'Cannot change a grievance from terminal status %', OLD.status;
    END IF;

    NEW.updated_at = NOW();

    IF NEW.status = 'CLOSED' THEN
        NEW.closed_at = NOW();
    ELSE
        NEW.closed_at = NULL;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;


CREATE TRIGGER trg_validate_grievance_status_transition
BEFORE UPDATE OF status ON grievances
FOR EACH ROW
EXECUTE FUNCTION validate_grievance_status_transition();


COMMIT;