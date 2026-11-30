
const ordersTable = document.getElementById(
    "orders-table"
);

const sortMessage = document.getElementById(
    "table-sort-message"
);

if (ordersTable) {
    const sortButtons =
        ordersTable.querySelectorAll(
            ".table-sort-button"
        );

    sortButtons.forEach((button) => {
        button.addEventListener(
            "click",
            () => {
                sortTableByButton(button);
            }
        );
    });
}

function sortTableByButton(button) {
    const tableBody = ordersTable.tBodies[0];

    const columnIndex = Number(
        button.dataset.columnIndex
    );

    const sortType =
        button.dataset.sortType;

    const columnLabel =
        button.dataset.columnLabel;

    const heading = button.closest("th");

    const currentDirection =
        heading.getAttribute("aria-sort");

    const newDirection =
        currentDirection === "ascending"
            ? "descending"
            : "ascending";

    const rows = Array.from(
        tableBody.rows
    );

    rows.sort((firstRow, secondRow) => {
        const firstCell =
            firstRow.cells[columnIndex];

        const secondCell =
            secondRow.cells[columnIndex];

        const firstValue =
            getSortValue(firstCell);

        const secondValue =
            getSortValue(secondCell);

        const firstIsEmpty =
            firstValue === "";

        const secondIsEmpty =
            secondValue === "";

        if (firstIsEmpty && secondIsEmpty) {
            return 0;
        }

        if (firstIsEmpty) {
            return 1;
        }

        if (secondIsEmpty) {
            return -1;
        }

        let comparison;

        if (sortType === "number") {
            comparison =
                Number(firstValue)
                - Number(secondValue);
        } else {
            comparison =
                firstValue.localeCompare(
                    secondValue,
                    undefined,
                    {
                        sensitivity: "base"
                    }
                );
        }

        if (newDirection === "ascending") {
            return comparison;
        }

        return -comparison;
    });

    rows.forEach((row) => {
        tableBody.appendChild(row);
    });

    resetSortHeadings();

    heading.setAttribute(
        "aria-sort",
        newDirection
    );

    const indicator =
        button.querySelector(
            ".sort-indicator"
        );

    indicator.textContent =
        newDirection === "ascending"
            ? "▲"
            : "▼";

    const directionDescription =
        newDirection === "ascending"
            ? "ascending"
            : "descending";

    sortMessage.textContent =
        `Orders sorted by ${columnLabel}, `
        + `${directionDescription}.`;
}

function getSortValue(cell) {
    if (cell.hasAttribute("data-sort-value")) {
        return cell.dataset.sortValue;
    }

    return cell.textContent.trim();
}

function resetSortHeadings() {
    const sortedHeadings =
        ordersTable.querySelectorAll(
            "th[aria-sort]"
        );

    sortedHeadings.forEach((heading) => {
        heading.removeAttribute(
            "aria-sort"
        );
    });

    const indicators =
        ordersTable.querySelectorAll(
            ".sort-indicator"
        );

    indicators.forEach((indicator) => {
        indicator.textContent = "▲▼";
    });
}

const orderActionSelects =
    document.querySelectorAll(
        ".order-action-select"
    );

orderActionSelects.forEach((actionSelect) => {
    const actionForm =
        actionSelect.closest("form");

    const reasonFields =
        actionForm.querySelector(
            ".rejection-reason-fields"
        );

    const reasonSelect =
        reasonFields.querySelector(
            'select[name="rejection_reason"]'
        );

    function updateRejectionReasonVisibility() {
        const isRejecting =
            actionSelect.value === "reject";

        reasonFields.hidden = !isRejecting;
        reasonSelect.required = isRejecting;

        if (!isRejecting) {
            reasonSelect.value = "";
        }
    }

    actionSelect.addEventListener(
        "change",
        updateRejectionReasonVisibility
    );

    updateRejectionReasonVisibility();
});
