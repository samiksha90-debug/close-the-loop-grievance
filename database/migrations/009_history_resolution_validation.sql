BEGIN;

-- 1. Automatically record initial grievance status.
CREATE OR REPLACE FUNCTION record_initial_grievance_status()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO grievance_status_history (
        grievance_id,
        previous_status,
        new_status,
        changed_by_citizen,
        change_reason
    )
    VALUES (
        NEW.grievance_id,
        NULL,
        NEW.status,
        NEW.citizen_id,
        'Initial grievance submission'
    );

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_record_initial_grievance_status
AFTER INSERT ON grievances
FOR EACH ROW
EXECUTE FUNCTION record_initial_grievance_status();


-- 2. Automatically record every subsequent status change.
CREATE OR REPLACE FUNCTION record_grievance_status_change()
RETURNS TRIGGER AS $$
DECLARE
    v_citizen_id UUID;
    v_staff_id UUID;
BEGIN
    IF NEW.status IS DISTINCT FROM OLD.status THEN

        v_citizen_id :=
            NULLIF(current_setting('app.actor_citizen_id', TRUE), '')::UUID;

        v_staff_id :=
            NULLIF(current_setting('app.actor_staff_id', TRUE), '')::UUID;

        IF (v_citizen_id IS NULL AND v_staff_id IS NULL)
           OR (v_citizen_id IS NOT NULL AND v_staff_id IS NOT NULL) THEN
            RAISE EXCEPTION
                'Exactly one actor identity must be set before changing grievance status';
        END IF;

        INSERT INTO grievance_status_history (
            grievance_id,
            previous_status,
            new_status,
            changed_by_citizen,
            changed_by_staff,
            change_reason
        )
        VALUES (
            NEW.grievance_id,
            OLD.status,
            NEW.status,
            v_citizen_id,
            v_staff_id,
            'Automatic status history record'
        );

    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_record_grievance_status_change
AFTER UPDATE OF status ON grievances
FOR EACH ROW
EXECUTE FUNCTION record_grievance_status_change();


-- 3. Only the currently assigned officer can submit a resolution.
CREATE OR REPLACE FUNCTION validate_resolution_submission()
RETURNS TRIGGER AS $$
DECLARE
    v_grievance_status VARCHAR(30);
    v_assigned_officer UUID;
BEGIN
    SELECT status
    INTO v_grievance_status
    FROM grievances
    WHERE grievance_id = NEW.grievance_id
    FOR UPDATE;

    IF v_grievance_status NOT IN ('IN_PROGRESS', 'DISPUTED') THEN
        RAISE EXCEPTION
            'Resolution can only be submitted for an IN_PROGRESS or DISPUTED grievance';
    END IF;

    SELECT officer_id
    INTO v_assigned_officer
    FROM grievance_assignments
    WHERE grievance_id = NEW.grievance_id
      AND is_active = TRUE;

    IF v_assigned_officer IS DISTINCT FROM NEW.submitted_by THEN
        RAISE EXCEPTION
            'Only the currently assigned officer can submit this resolution';
    END IF;

    IF NEW.citizen_response <> 'PENDING' THEN
        RAISE EXCEPTION
            'A new resolution must have PENDING citizen response';
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_validate_resolution_submission
BEFORE INSERT ON grievance_resolutions
FOR EACH ROW
EXECUTE FUNCTION validate_resolution_submission();


-- 4. Validate citizen acceptance or dispute.
CREATE OR REPLACE FUNCTION validate_citizen_resolution_response()
RETURNS TRIGGER AS $$
DECLARE
    v_owner_id UUID;
    v_actor_id UUID;
BEGIN
    IF NEW.citizen_response IS DISTINCT FROM OLD.citizen_response THEN

        IF OLD.citizen_response <> 'PENDING'
           OR NEW.citizen_response NOT IN ('ACCEPTED', 'DISPUTED') THEN
            RAISE EXCEPTION
                'Only a pending resolution can be accepted or disputed';
        END IF;

        v_actor_id :=
            NULLIF(current_setting('app.actor_citizen_id', TRUE), '')::UUID;

        SELECT citizen_id
        INTO v_owner_id
        FROM grievances
        WHERE grievance_id = NEW.grievance_id
        FOR UPDATE;

        IF v_actor_id IS NULL OR v_actor_id <> v_owner_id THEN
            RAISE EXCEPTION
                'Only the citizen who submitted the grievance can respond to its resolution';
        END IF;

        NEW.citizen_responded_at = NOW();

    ELSIF NEW.citizen_response_details IS DISTINCT FROM OLD.citizen_response_details THEN

        RAISE EXCEPTION
            'Response details cannot be changed independently of the citizen response';

    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_validate_citizen_resolution_response
BEFORE UPDATE ON grievance_resolutions
FOR EACH ROW
EXECUTE FUNCTION validate_citizen_resolution_response();


-- 5. Automatically update grievance status after citizen response.
CREATE OR REPLACE FUNCTION apply_citizen_resolution_response()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.citizen_response IS DISTINCT FROM OLD.citizen_response THEN

        UPDATE grievances
        SET status = CASE
            WHEN NEW.citizen_response = 'ACCEPTED' THEN 'CLOSED'
            WHEN NEW.citizen_response = 'DISPUTED' THEN 'DISPUTED'
        END
        WHERE grievance_id = NEW.grievance_id;

    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_apply_citizen_resolution_response
AFTER UPDATE OF citizen_response ON grievance_resolutions
FOR EACH ROW
EXECUTE FUNCTION apply_citizen_resolution_response();


-- 6. Only one unresolved resolution per grievance.
CREATE UNIQUE INDEX uq_one_pending_resolution_per_grievance
ON grievance_resolutions(grievance_id)
WHERE citizen_response = 'PENDING';


COMMIT;