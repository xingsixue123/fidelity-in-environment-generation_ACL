`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: simplified 16-bit CPU (multi-cycle, memory through the shared data bus).
// (The candidate includes the provided Control / RF / ALU modules itself, so they are not
//  defined here; this model implements the instruction semantics directly.)
//
//  FETCH : readM=1, address=PC; the instruction is captured at the rising edge with inputReady=1
//  EXEC  : one cycle, readM=0, address=PC; output_port = rs value for WWD (16'bz otherwise).
//          At the next edge a non-memory instruction writes the register file, updates PC and
//          num_inst and the next fetch starts.
//  MEM   : (LWD/SWD only, after EXEC) address = rs + sext(imm); LWD: readM=1, SWD: drives
//          rt value on data; completes at the edge with inputReady=1.
//  HALT  : HLT stops execution.
//  reset_n: asynchronous, active low: PC, num_inst, register file cleared, readM=0.
module RefModule (
    output            readM,
    output     [15:0] address,
    inout      [15:0] data,
    input             inputReady,
    input             reset_n,
    input             clk,
    output reg [15:0] num_inst,
    output     [15:0] output_port
);
    localparam [1:0] S_IF = 2'd0, S_EX = 2'd1, S_MEM = 2'd2, S_HALT = 2'd3;
    localparam [3:0] O_BNE = 4'd0, O_BEQ = 4'd1, O_BGZ = 4'd2, O_BLZ = 4'd3, O_ADI = 4'd4,
                     O_ORI = 4'd5, O_LHI = 4'd6, O_LWD = 4'd7, O_SWD = 4'd8, O_JMP = 4'd9,
                     O_JAL = 4'd10, O_R = 4'd15;

    reg [1:0]  st;
    reg [15:0] pc, ir;
    reg [15:0] r0, r1, r2, r3;

    wire [3:0]  op  = ir[15:12];
    wire [1:0]  rs  = ir[11:10];
    wire [1:0]  rt  = ir[9:8];
    wire [1:0]  rd  = ir[7:6];
    wire [5:0]  fn  = ir[5:0];
    wire [15:0] simm = {{8{ir[7]}}, ir[7:0]};
    wire [15:0] va = (rs == 2'd0) ? r0 : (rs == 2'd1) ? r1 : (rs == 2'd2) ? r2 : r3;
    wire [15:0] vb = (rt == 2'd0) ? r0 : (rt == 2'd1) ? r1 : (rt == 2'd2) ? r2 : r3;
    wire [15:0] pc1 = pc + 16'd1;
    wire [15:0] maddr = va + simm;
    wire        is_mem = (op == O_LWD) || (op == O_SWD);
    wire        is_hlt = (op == O_R) && (fn == 6'd29);

    reg [15:0] res, npc;
    reg        wen;
    reg [1:0]  wa;
    always @(*) begin
        res = 16'd0; wen = 1'b0; wa = rd; npc = pc1;
        case (op)
            O_R: case (fn)
                6'd0:  begin res = va + vb;            wen = 1'b1; end
                6'd1:  begin res = va - vb;            wen = 1'b1; end
                6'd2:  begin res = va & vb;            wen = 1'b1; end
                6'd3:  begin res = va | vb;            wen = 1'b1; end
                6'd4:  begin res = ~va;                wen = 1'b1; end
                6'd5:  begin res = ~va + 16'd1;        wen = 1'b1; end
                6'd6:  begin res = va << 1;            wen = 1'b1; end
                6'd7:  begin res = {va[15], va[15:1]}; wen = 1'b1; end
                6'd25: begin npc = va; end                               // JPR
                6'd26: begin res = pc1; wen = 1'b1; npc = va; end        // JRL
                default: ;                                               // WWD, HLT, others
            endcase
            O_ADI: begin res = va + simm;            wen = 1'b1; wa = rt; end
            O_ORI: begin res = va | simm;            wen = 1'b1; wa = rt; end
            O_LHI: begin res = {ir[7:0], 8'h00};     wen = 1'b1; wa = rt; end
            O_LWD: begin wa = rt; end
            O_BNE: if (va != vb)          npc = pc + simm;
            O_BEQ: if (va == vb)          npc = pc + simm;
            O_BGZ: if ($signed(va) > 0)   npc = pc + simm;
            O_BLZ: if ($signed(va) < 0)   npc = pc + simm;
            O_JMP: npc = {pc[15:12], ir[11:0]};
            O_JAL: begin npc = {pc[15:12], ir[11:0]}; res = pc1; wen = 1'b1; wa = 2'd3; end
            default: ;
        endcase
    end

    assign readM       = reset_n && ((st == S_IF) || (st == S_MEM && op == O_LWD));
    assign address     = (st == S_MEM) ? maddr : pc;
    assign data        = (st == S_MEM && op == O_SWD) ? vb : 16'bz;
    assign output_port = (st == S_EX && op == O_R && fn == 6'd28) ? va : 16'bz;

    task wr_reg;
        input [1:0]  a;
        input [15:0] v;
        begin
            case (a)
                2'd0: r0 <= v;
                2'd1: r1 <= v;
                2'd2: r2 <= v;
                default: r3 <= v;
            endcase
        end
    endtask

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            st <= S_IF; pc <= 16'd0; ir <= 16'd0; num_inst <= 16'd0;
            r0 <= 16'd0; r1 <= 16'd0; r2 <= 16'd0; r3 <= 16'd0;
        end else begin
            case (st)
                S_IF: if (inputReady) begin ir <= data; st <= S_EX; end
                S_EX: begin
                    if (is_hlt) st <= S_HALT;
                    else if (is_mem) st <= S_MEM;
                    else begin
                        if (wen) wr_reg(wa, res);
                        pc <= npc; num_inst <= num_inst + 16'd1; st <= S_IF;
                    end
                end
                S_MEM: if (inputReady) begin
                    if (op == O_LWD) wr_reg(rt, data);
                    pc <= npc; num_inst <= num_inst + 16'd1; st <= S_IF;
                end
                default: ;
            endcase
        end
    end
endmodule
