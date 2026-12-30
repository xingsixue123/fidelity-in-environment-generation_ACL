// Reference model of the simplified 16-bit multi-cycle CPU (TopModule of the prompt).
// Self-contained single module (does not use the candidate's Control/RF/ALU).
// Parameters LWD_X / SWD_X select an optional extra write-back cycle after the memory
// access of LWD / SWD completes (the prompt's stage list allows it; the default 0 commits
// in the same edge that finishes the memory access).  The testbench instantiates all four
// combinations; the default instance (0,0) is "the" reference.
// Outputs that the prompt leaves unspecified are driven to X (don't care for the testbench):
//   address while reset_n is low, in the optional write-back cycle and in the halted state;
//   num_inst once halted.
module RefModule #(
    parameter LWD_X = 0,
    parameter SWD_X = 0
) (
    output        readM,
    output [15:0] address,
    inout  [15:0] data,
    input         inputReady,
    input         reset_n,
    input         clk,
    output [15:0] num_inst,
    output [15:0] output_port
);
    localparam [2:0] S_FETCH = 3'd0, S_EXEC = 3'd1, S_MEM = 3'd2, S_WB = 3'd3, S_HALT = 3'd4;

    reg [2:0]  state;
    reg [15:0] pc, ir, dreg, ninst;
    reg [15:0] rf0, rf1, rf2, rf3;

    // ---------------- decode ----------------
    wire [3:0]  op   = ir[15:12];
    wire [1:0]  rs   = ir[11:10];
    wire [1:0]  rt   = ir[9:8];
    wire [1:0]  rd   = ir[7:6];
    wire [5:0]  fn   = ir[5:0];
    wire [15:0] simm = {{8{ir[7]}}, ir[7:0]};

    wire isR   = (op == 4'd15);
    wire isADI = (op == 4'd4);
    wire isORI = (op == 4'd5);
    wire isLHI = (op == 4'd6);
    wire isLWD = (op == 4'd7);
    wire isSWD = (op == 4'd8);
    wire isBNE = (op == 4'd0);
    wire isBEQ = (op == 4'd1);
    wire isBGZ = (op == 4'd2);
    wire isBLZ = (op == 4'd3);
    wire isJMP = (op == 4'd9);
    wire isJAL = (op == 4'd10);
    wire isJPR = isR && (fn == 6'd25);
    wire isJRL = isR && (fn == 6'd26);
    wire isWWD = isR && (fn == 6'd28);
    wire isHLT = isR && (fn == 6'd29);
    wire isMem = isLWD | isSWD;

    function [15:0] rdreg(input [1:0] i, input [15:0] r0, input [15:0] r1, input [15:0] r2, input [15:0] r3);
        case (i)
            2'd0: rdreg = r0;
            2'd1: rdreg = r1;
            2'd2: rdreg = r2;
            default: rdreg = r3;
        endcase
    endfunction

    wire [15:0] a = rdreg(rs, rf0, rf1, rf2, rf3);
    wire [15:0] b = rdreg(rt, rf0, rf1, rf2, rf3);

    wire useImm = isADI | isORI | isLHI | isLWD | isSWD;
    wire [15:0] opb = useImm ? simm : b;

    reg [15:0] res;
    always @* begin
        res = 16'bx;
        if (isR) begin
            case (fn)
                6'd0: res = a + opb;
                6'd1: res = a - opb;
                6'd2: res = a & opb;
                6'd3: res = a | opb;
                6'd4: res = ~a;
                6'd5: res = ~a + 16'd1;
                6'd6: res = a << 1;
                6'd7: res = $signed(a) >>> 1;
                default: res = 16'bx;
            endcase
        end else if (isADI | isLWD | isSWD) res = a + simm;
        else if (isORI) res = a | simm;
        else if (isLHI) res = {ir[7:0], 8'b0};
    end

    wire wb_en = (isR && (fn <= 6'd7 || fn == 6'd26)) || isADI || isORI || isLHI || isLWD || isJAL;
    wire [1:0] wb_addr = isJAL ? 2'd3 : (isR ? rd : rt);
    wire [15:0] pc1 = pc + 16'd1;

    wire taken = (isBNE && (a != b)) || (isBEQ && (a == b)) ||
                 (isBGZ && ($signed(a) > 0)) || (isBLZ && ($signed(a) < 0));
    wire [15:0] next_pc = (isJMP | isJAL) ? {pc[15:12], ir[11:0]} :
                          (isJPR | isJRL) ? a :
                          taken           ? (pc + simm) : pc1;

    // value written back when the instruction commits; `ldval` is the loaded word
    wire [15:0] ldval = (state == S_WB) ? dreg : data;
    wire [15:0] wb_val = (isJAL | isJRL) ? pc1 : (isLWD ? ldval : res);

    // ---------------- sequencing ----------------
    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state <= S_FETCH;
            pc <= 16'd0; ir <= 16'd0; dreg <= 16'd0; ninst <= 16'd0;
            rf0 <= 16'd0; rf1 <= 16'd0; rf2 <= 16'd0; rf3 <= 16'd0;
        end else begin
            case (state)
                S_FETCH: if (inputReady) begin
                    ir <= data;
                    state <= S_EXEC;
                end
                S_EXEC: begin
                    if (isHLT) state <= S_HALT;
                    else if (isMem) state <= S_MEM;
                    else commit;
                end
                S_MEM: if (inputReady) begin
                    if (isLWD) dreg <= data;
                    if (isLWD ? (LWD_X != 0) : (SWD_X != 0)) state <= S_WB;
                    else commit;
                end
                S_WB: commit;
                default: ;
            endcase
        end
    end

    task commit;
        begin
            if (wb_en) begin
                case (wb_addr)
                    2'd0: rf0 <= wb_val;
                    2'd1: rf1 <= wb_val;
                    2'd2: rf2 <= wb_val;
                    default: rf3 <= wb_val;
                endcase
            end
            pc <= next_pc;
            ninst <= ninst + 16'd1;
            state <= S_FETCH;
        end
    endtask

    // ---------------- outputs ----------------
    assign readM    = reset_n & ((state == S_FETCH) | ((state == S_MEM) & isLWD));
    // address is not specified while reset_n is low (PC is 0, but nothing is promised about the bus)
    assign address  = !reset_n ? 16'bx :
                      (state == S_FETCH || state == S_EXEC) ? pc :
                      (state == S_MEM) ? res : 16'bx;
    assign data     = ((state == S_MEM) && isSWD) ? b : 16'bz;
    assign output_port = ((state == S_EXEC) && isWWD) ? a : 16'bz;
    assign num_inst = (state == S_HALT) ? 16'bx : ninst;
endmodule
