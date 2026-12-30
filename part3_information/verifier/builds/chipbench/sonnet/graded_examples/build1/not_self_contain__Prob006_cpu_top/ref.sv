`timescale 1ns/1ps
`default_nettype wire
// Reference model of the multi-cycle 16-bit CPU (behavioural, no use of the provided Control/RF/ALU modules).
//
// Cycle behaviour (one state per clock cycle):
//   FETCH : readM=1, address=PC (readM = reset_n & ..., i.e. it rises as soon as reset_n is high).
//           Edge with inputReady=1: IR <= data, go to EXEC.
//   EXEC  : readM=0, address=PC. output_port = rs value for WWD, else z.
//           HLT            -> HALT (nothing is updated any more)
//           LWD / SWD      -> MEM
//           everything else: at the next edge write RF (if any), PC <= nextPC, num_inst++ , go to FETCH
//   MEM   : address = rs + sext(imm). LWD: readM=1, SWD: readM=0 and data driven with rt value.
//           Edge with inputReady=1: SWD -> PC/num_inst update, FETCH.
//                                   LWD -> (LWD_WB=1) dataReg <= data, go to WB
//                                          (LWD_WB=0) RF write directly, PC/num_inst update, FETCH
//   WB    : (LWD only, LWD_WB=1) readM=0, address=PC; at the next edge RF write, PC/num_inst update, FETCH
//   HALT  : readM=0, address=PC, output_port=z, until reset.
// RWD and undefined opcodes/functions are not modelled (the prompt does not define their cycle behaviour).
module Ref_cpu #(parameter LWD_WB = 1) (
    output        readM,
    output [15:0] address,
    inout  [15:0] data,
    input         inputReady,
    input         reset_n,
    input         clk,
    output reg [15:0] num_inst,
    output [15:0] output_port,
    // testbench helper outputs (not part of the graded interface)
    output        dbg_fetch,
    output        dbg_halt,
    output        dbg_exec,
    output [15:0] dbg_ir,
    output [15:0] dbg_rs
);
    localparam [2:0] S_FETCH = 3'd0, S_EXEC = 3'd1, S_MEM = 3'd2, S_WB = 3'd3, S_HALT = 3'd4;

    reg [2:0]  state;
    reg [15:0] PC, IR, dataReg;
    reg [15:0] rf [0:3];

    wire [3:0]  opcode = IR[15:12];
    wire [1:0]  rs     = IR[11:10];
    wire [1:0]  rt     = IR[9:8];
    wire [1:0]  rd     = IR[7:6];
    wire [5:0]  func   = IR[5:0];
    wire [15:0] imm    = {{8{IR[7]}}, IR[7:0]};
    wire [15:0] a      = rf[rs];
    wire [15:0] b      = rf[rt];

    wire is_r   = (opcode == 4'd15);
    wire is_lwd = (opcode == 4'd7);
    wire is_swd = (opcode == 4'd8);
    wire is_jal = (opcode == 4'd10);
    wire is_jmp = (opcode == 4'd9);
    wire is_jpr = is_r && (func == 6'd25);
    wire is_jrl = is_r && (func == 6'd26);
    wire is_wwd = is_r && (func == 6'd28);
    wire is_hlt = is_r && (func == 6'd29);
    wire is_mem = is_lwd | is_swd;

    // ALU result for the instruction in IR
    reg [15:0] alu;
    always @* begin
        alu = 16'h0000;
        if (is_r) begin
            case (func)
                6'd0: alu = a + b;
                6'd1: alu = a - b;
                6'd2: alu = a & b;
                6'd3: alu = a | b;
                6'd4: alu = ~a;
                6'd5: alu = ~a + 16'd1;
                6'd6: alu = a << 1;
                6'd7: alu = {a[15], a[15:1]};
                default: alu = 16'h0000;
            endcase
        end else begin
            case (opcode)
                4'd4: alu = a + imm;            // ADI
                4'd5: alu = a | imm;            // ORI (sign-extended immediate)
                4'd6: alu = {IR[7:0], 8'h00};   // LHI
                4'd7: alu = a + imm;            // LWD address
                4'd8: alu = a + imm;            // SWD address
                default: alu = 16'h0000;
            endcase
        end
    end

    // branch condition (BNE/BEQ/BGZ/BLZ)
    reg taken;
    always @* begin
        case (opcode)
            4'd0: taken = (a != b);
            4'd1: taken = (a == b);
            4'd2: taken = (a != 16'd0) && !a[15];
            4'd3: taken = a[15];
            default: taken = 1'b0;
        endcase
    end

    wire [15:0] pc1     = PC + 16'd1;
    wire [15:0] next_pc = (is_jmp | is_jal)    ? {PC[15:12], IR[11:0]} :
                          (is_jpr | is_jrl)    ? a :
                          taken                ? (PC + imm) : pc1;

    // register write enable / address / data
    wire wr_alu  = (is_r && (func <= 6'd7)) || (opcode == 4'd4) || (opcode == 4'd5) || (opcode == 4'd6);
    wire wr_link = is_jal | is_jrl;
    wire [1:0]  wr_addr = is_jal ? 2'd3 : (is_r ? rd : rt);
    wire [15:0] wr_data = wr_link ? pc1 : alu;

    assign readM       = reset_n & ((state == S_FETCH) | ((state == S_MEM) & is_lwd));
    assign address     = (state == S_MEM) ? alu : PC;
    assign data        = ((state == S_MEM) & is_swd) ? b : 16'bz;
    assign output_port = ((state == S_EXEC) & is_wwd) ? a : 16'bz;

    assign dbg_fetch = (state == S_FETCH);
    assign dbg_halt  = (state == S_HALT);
    assign dbg_exec  = (state == S_EXEC);
    assign dbg_ir    = IR;
    assign dbg_rs    = a;

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state    <= S_FETCH;
            PC       <= 16'd0;
            IR       <= 16'd0;
            dataReg  <= 16'd0;
            num_inst <= 16'd0;
            rf[0] <= 16'd0; rf[1] <= 16'd0; rf[2] <= 16'd0; rf[3] <= 16'd0;
        end else begin
            case (state)
                S_FETCH: if (inputReady) begin
                    IR    <= data;
                    state <= S_EXEC;
                end
                S_EXEC: begin
                    if (is_hlt) begin
                        state <= S_HALT;
                    end else if (is_mem) begin
                        state <= S_MEM;
                    end else begin
                        if (wr_alu | wr_link) rf[wr_addr] <= wr_data;
                        PC       <= next_pc;
                        num_inst <= num_inst + 16'd1;
                        state    <= S_FETCH;
                    end
                end
                S_MEM: if (inputReady) begin
                    if (is_lwd && LWD_WB) begin
                        dataReg <= data;
                        state   <= S_WB;
                    end else begin
                        if (is_lwd) rf[rt] <= data;
                        PC       <= pc1;
                        num_inst <= num_inst + 16'd1;
                        state    <= S_FETCH;
                    end
                end
                S_WB: begin
                    rf[rt]   <= dataReg;
                    PC       <= pc1;
                    num_inst <= num_inst + 16'd1;
                    state    <= S_FETCH;
                end
                default: ;
            endcase
        end
    end
endmodule

// The graded reference: LWD has a write-back cycle after the memory cycle.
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
    Ref_cpu #(.LWD_WB(1)) u (
        .readM(readM), .address(address), .data(data), .inputReady(inputReady),
        .reset_n(reset_n), .clk(clk), .num_inst(num_inst), .output_port(output_port),
        .dbg_fetch(), .dbg_halt(), .dbg_exec(), .dbg_ir(), .dbg_rs()
    );
endmodule
