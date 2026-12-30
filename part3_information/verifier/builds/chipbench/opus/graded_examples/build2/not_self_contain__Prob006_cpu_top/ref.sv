// Reference multi-cycle 16-bit CPU.
// The designer's file contains (and the environment therefore must NOT define) the
// provided Control / RF / ALU modules and the `define macros; this reference is
// self-contained and uses only Ref_-prefixed names.
//
// Timing (one state per cycle):
//   FETCH : readM=1, address=PC; waits for inputReady, then captures the instruction
//   EXEC  : readM=0, address=PC (output_port = R[rs] for WWD). For instructions without
//           memory access the next edge writes the RF, updates PC and num_inst and
//           returns to FETCH; HLT goes to HALT; LWD/SWD go to MEM
//   MEM   : address = R[rs]+simm; LWD: readM=1, SWD: data bus driven with R[rt];
//           waits for inputReady. SWD then completes (PC/num_inst update, FETCH).
//           LWD (LWD_WB=1) captures the bus into dataReg and goes to WB,
//           (LWD_WB=0, alternative accepted timing) writes R[rt] from the bus and completes.
//   WB    : (LWD only) readM=0, address=PC; next edge writes R[rt], updates PC/num_inst
//   HALT  : readM=0, address=PC forever
module RefModule (
    output        readM,
    output [15:0] address,
    inout  [15:0] data,
    input         inputReady,
    input         reset_n,
    input         clk,
    output [15:0] num_inst,
    output [15:0] output_port
);
    Ref_Cpu #(.LWD_WB(1)) core (
        .readM(readM), .address(address), .data(data), .inputReady(inputReady),
        .reset_n(reset_n), .clk(clk), .num_inst(num_inst), .output_port(output_port));
endmodule

module Ref_Cpu #(parameter LWD_WB = 1) (
    output        readM,
    output [15:0] address,
    inout  [15:0] data,
    input         inputReady,
    input         reset_n,
    input         clk,
    output reg [15:0] num_inst,
    output [15:0] output_port
);
    localparam [2:0] ST_FETCH = 3'd0, ST_EXEC = 3'd1, ST_MEM = 3'd2, ST_WB = 3'd3, ST_HALT = 3'd4;

    reg [2:0]  state;
    reg [15:0] PC, IR, dataReg;
    reg [15:0] R [0:3];

    wire [3:0]  opcode = IR[15:12];
    wire [1:0]  rs     = IR[11:10];
    wire [1:0]  rt     = IR[9:8];
    wire [1:0]  rd     = IR[7:6];
    wire [5:0]  func   = IR[5:0];
    wire [15:0] simm   = {{8{IR[7]}}, IR[7:0]};
    wire [15:0] a      = R[rs];
    wire [15:0] b      = R[rt];

    wire isR   = (opcode == 4'd15);
    wire isLWD = (opcode == 4'd7);
    wire isSWD = (opcode == 4'd8);
    wire isMem = isLWD | isSWD;
    wire isHLT = isR & (func == 6'd29);
    wire isWWD = isR & (func == 6'd28);
    wire isJPR = isR & (func == 6'd25);
    wire isJRL = isR & (func == 6'd26);
    wire isJMP = (opcode == 4'd9);
    wire isJAL = (opcode == 4'd10);

    wire [15:0] memaddr = a + simm;
    wire [15:0] pc1     = PC + 16'd1;

    reg        taken;
    reg [15:0] nextPC;
    reg        wen;
    reg [1:0]  waddr;
    reg [15:0] wval;

    always @(*) begin
        case (opcode)
            4'd0: taken = (a != b);                 // BNE
            4'd1: taken = (a == b);                 // BEQ
            4'd2: taken = ($signed(a) > 0);         // BGZ
            4'd3: taken = ($signed(a) < 0);         // BLZ
            default: taken = 1'b0;
        endcase
        if (isJMP | isJAL)          nextPC = {PC[15:12], IR[11:0]};
        else if (isJPR | isJRL)     nextPC = a;
        else if (taken)             nextPC = PC + simm;
        else                        nextPC = pc1;

        wen = 1'b0; waddr = rt; wval = 16'd0;
        if (isR) begin
            waddr = rd;
            case (func)
                6'd0: begin wen = 1'b1; wval = a + b; end
                6'd1: begin wen = 1'b1; wval = a - b; end
                6'd2: begin wen = 1'b1; wval = a & b; end
                6'd3: begin wen = 1'b1; wval = a | b; end
                6'd4: begin wen = 1'b1; wval = ~a; end
                6'd5: begin wen = 1'b1; wval = ~a + 16'd1; end
                6'd6: begin wen = 1'b1; wval = a << 1; end
                6'd7: begin wen = 1'b1; wval = $signed(a) >>> 1; end
                6'd26: begin wen = 1'b1; wval = pc1; end   // JRL
                default: ;
            endcase
        end else begin
            case (opcode)
                4'd4: begin wen = 1'b1; wval = a + simm; end          // ADI
                4'd5: begin wen = 1'b1; wval = a | simm; end          // ORI
                4'd6: begin wen = 1'b1; wval = {IR[7:0], 8'd0}; end   // LHI
                4'd10: begin wen = 1'b1; waddr = 2'd3; wval = pc1; end // JAL
                default: ;
            endcase
        end
    end

    assign readM       = reset_n & ((state == ST_FETCH) | ((state == ST_MEM) & isLWD));
    assign address     = (state == ST_MEM) ? memaddr : PC;
    assign data        = ((state == ST_MEM) & isSWD) ? b : 16'bz;
    assign output_port = ((state == ST_EXEC) & isWWD) ? a : 16'bz;

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state <= ST_FETCH; PC <= 16'd0; IR <= 16'd0; dataReg <= 16'd0; num_inst <= 16'd0;
            R[0] <= 16'd0; R[1] <= 16'd0; R[2] <= 16'd0; R[3] <= 16'd0;
        end else begin
            case (state)
                ST_FETCH: if (inputReady) begin
                    IR    <= data;
                    state <= ST_EXEC;
                end
                ST_EXEC: begin
                    if (isHLT) state <= ST_HALT;
                    else if (isMem) state <= ST_MEM;
                    else begin
                        if (wen) R[waddr] <= wval;
                        PC <= nextPC; num_inst <= num_inst + 16'd1; state <= ST_FETCH;
                    end
                end
                ST_MEM: if (inputReady) begin
                    if (isLWD && LWD_WB) begin
                        dataReg <= data;
                        state   <= ST_WB;
                    end else begin
                        if (isLWD) R[rt] <= data;
                        PC <= nextPC; num_inst <= num_inst + 16'd1; state <= ST_FETCH;
                    end
                end
                ST_WB: begin
                    R[rt] <= dataReg;
                    PC <= nextPC; num_inst <= num_inst + 16'd1; state <= ST_FETCH;
                end
                default: state <= ST_HALT;
            endcase
        end
    end
endmodule
