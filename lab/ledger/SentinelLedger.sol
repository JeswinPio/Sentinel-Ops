// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;

/// Sentinel-Ops ledger: 2-of-3 operator approval for risky fixes, and audit-chain anchors.
/// Compiled once into SentinelLedger.json (see lab/ledger/compile.js); the app never compiles.
contract SentinelLedger {
    uint8 public constant THRESHOLD = 2;
    address public immutable recorder; // Sentinel-Ops' own account: the only one that may anchor
    mapping(address => bool) public isOperator;

    mapping(bytes32 => uint8) public approvals;
    mapping(bytes32 => mapping(address => bool)) public approvedBy;
    mapping(bytes32 => bool) public denied;

    uint256[] public anchoredSeqs;
    mapping(uint256 => bytes32) public anchors;

    event Approved(bytes32 indexed request, address operator, uint8 count);
    event Denied(bytes32 indexed request, address operator);
    event Anchored(uint256 indexed seq, bytes32 head);

    constructor(address op1, address op2, address op3, address recorder_) {
        require(op1 != op2 && op1 != op3 && op2 != op3, "operators must differ");
        isOperator[op1] = true;
        isOperator[op2] = true;
        isOperator[op3] = true;
        recorder = recorder_;
    }

    function approve(bytes32 request) external {
        require(isOperator[msg.sender], "not an operator");
        require(!denied[request], "request was denied");
        require(!approvedBy[request][msg.sender], "already approved by this operator");
        approvedBy[request][msg.sender] = true;
        approvals[request] += 1;
        emit Approved(request, msg.sender, approvals[request]);
    }

    function deny(bytes32 request) external {
        require(isOperator[msg.sender], "not an operator");
        denied[request] = true;
        emit Denied(request, msg.sender);
    }

    function isApproved(bytes32 request) external view returns (bool) {
        return !denied[request] && approvals[request] >= THRESHOLD;
    }

    /// Append-only: a seq can be anchored once, and only in increasing order.
    function anchor(uint256 seq, bytes32 head) external {
        require(msg.sender == recorder, "only the recorder may anchor");
        require(anchoredSeqs.length == 0 || seq > anchoredSeqs[anchoredSeqs.length - 1], "seq must increase");
        anchoredSeqs.push(seq);
        anchors[seq] = head;
        emit Anchored(seq, head);
    }

    function anchorCount() external view returns (uint256) {
        return anchoredSeqs.length;
    }
}
