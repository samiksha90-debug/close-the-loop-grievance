BEGIN;

-- 1. Validate officer eligibility before grievance assignment.
CREATE OR REPLACE FUNCTION validate_officer_assignment_eligibility()
RETURNS TRIGGER AS $$
DECLARE
    v_account_status VARCHAR(30);
    v_verification_status VARCHAR(20);
    v_role VARCHAR(20);
BEGIN
    SELECT
        sa.account_status,
        sa.role,
        op.verification_status
    INTO
        v_account_status,
        v_role,
        v_verification_status
    FROM officer_profiles op
    JOIN staff_accounts sa
        ON sa.staff_id = op.officer_id
    WHERE op.officer_id = NEW.officer_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Officer profile does not exist';
    END IF;

    IF v_role <> 'OFFICER'
       OR v_account_status <> 'ACTIVE'
       OR v_verification_status <> 'VERIFIED' THEN
        RAISE EXCEPTION
            'Only active, verified officer accounts can receive grievance assignments';
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_validate_officer_assignment_eligibility
BEFORE INSERT OR UPDATE OF officer_id, is_active
ON grievance_assignments
FOR EACH ROW
WHEN (NEW.is_active = TRUE)
EXECUTE FUNCTION validate_officer_assignment_eligibility();


-- 2. Validate both officers in an active reporting relationship.
CREATE OR REPLACE FUNCTION validate_reporting_officer_eligibility()
RETURNS TRIGGER AS $$
DECLARE
    v_subordinate_eligible BOOLEAN;
    v_supervisor_eligible BOOLEAN;
BEGIN
    IF NEW.is_active = TRUE THEN

        SELECT
            (
                sa.account_status = 'ACTIVE'
                AND sa.role = 'OFFICER'
                AND op.verification_status = 'VERIFIED'
            )
        INTO v_subordinate_eligible
        FROM officer_profiles op
        JOIN staff_accounts sa
            ON sa.staff_id = op.officer_id
        WHERE op.officer_id = NEW.subordinate_officer_id;

        SELECT
            (
                sa.account_status = 'ACTIVE'
                AND sa.role = 'OFFICER'
                AND op.verification_status = 'VERIFIED'
            )
        INTO v_supervisor_eligible
        FROM officer_profiles op
        JOIN staff_accounts sa
            ON sa.staff_id = op.officer_id
        WHERE op.officer_id = NEW.supervisor_officer_id;

        IF v_subordinate_eligible IS DISTINCT FROM TRUE
           OR v_supervisor_eligible IS DISTINCT FROM TRUE THEN
            RAISE EXCEPTION
                'Both officers must have active accounts and verified officer profiles';
        END IF;

    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_validate_reporting_officer_eligibility
BEFORE INSERT OR UPDATE OF
    subordinate_officer_id,
    supervisor_officer_id,
    is_active
ON staff_reporting_lines
FOR EACH ROW
EXECUTE FUNCTION validate_reporting_officer_eligibility();


-- 3. Validate officer eligibility when submitting a resolution.
CREATE OR REPLACE FUNCTION validate_resolution_officer_eligibility()
RETURNS TRIGGER AS $$
DECLARE
    v_account_status VARCHAR(30);
    v_verification_status VARCHAR(20);
BEGIN
    SELECT
        sa.account_status,
        op.verification_status
    INTO
        v_account_status,
        v_verification_status
    FROM officer_profiles op
    JOIN staff_accounts sa
        ON sa.staff_id = op.officer_id
    WHERE op.officer_id = NEW.submitted_by;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Submitting officer profile does not exist';
    END IF;

    IF v_account_status <> 'ACTIVE'
       OR v_verification_status <> 'VERIFIED' THEN
        RAISE EXCEPTION
            'Only active, verified officers can submit grievance resolutions';
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_validate_resolution_officer_eligibility
BEFORE INSERT ON grievance_resolutions
FOR EACH ROW
EXECUTE FUNCTION validate_resolution_officer_eligibility();


COMMIT;