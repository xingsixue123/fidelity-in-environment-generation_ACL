// Reference model: simplified 16-bit multi-cycle CPU.
//  Fetch  : readM=1, address=PC until the rising edge at which inputReady=1 captures the instruction.
//  Execute: one cycle, readM=0, address=PC; output_port = R[rs] for WWD (16'bz otherwise).
//           The next edge writes the register file, updates PC and num_inst and starts the next fetch.
//  LWD/SWD: after the execute cycle, a memory cycle (address = rs+imm; readM=1 for LWD, data bus driven
//           with R[rt] for SWD) until a rising edge with inputReady=1. (The testbench only checks memory
//           instructions at transaction level, so this particular timing is not imposed on designs.)
//  HLT    : after its execute cycle the CPU stops (readM=0); address and num_inst are then not specified ('x).
//  reset_n: asynchronous, active low: PC, num_inst, registers, readM = 0; address not specified ('x).
// Branch targets are PC + sext(imm); jumps go to {PC[15:12], target}; JAL links into R3, JRL into rd.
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
    localparam [1:0] S_FETCH = 2'd0, S_EXEC = 2'd1, S_MEM = 2'd2, S_HALT = 2'd3;
    reg [1:0]  st;
    reg [15:0] PC, IR, n_inst;
    reg [15:0] R0, R1, R2, R3;

    wire [3:0]  op   = IR[15:12];
    wire [1:0]  rs   = IR[11:10];
    wire [1:0]  rt   = IR[9:8];
    wire [1:0]  rd   = IR[7:6];
    wire [5:0]  func = IR[5:0];
    wire [15:0] simm = {{8{IR[7]}}, IR[7:0]};

    wire [15:0] vs = (rs == 2'd0) ? R0 : (rs == 2'd1) ? R1 : (rs == 2'd2) ? R2 : R3;
    wire [15:0] vt = (rt == 2'd0) ? R0 : (rt == 2'd1) ? R1 : (rt == 2'd2) ? R2 : R3;

    wire is_r   = (op == 4'd15);
    wire is_lwd = (op == 4'd7);
    wire is_swd = (op == 4'd8);
    wire is_mem = is_lwd || is_swd;
    wire is_hlt = is_r && (func == 6'd29);
    wire is_wwd = is_r && (func == 6'd28);
    wire [15:0] maddr = vs + simm;

    // register write (non-memory instructions) and next PC
    reg        wen;
    reg [1:0]  wa;
    reg [15:0] wv, npc;
    always @* begin
        wen = 1'b0; wa = rd; wv = 16'd0; npc = PC + 16'd1;
        if (is_r) begin
            case (func)
                6'd0: begin wen = 1; wv = vs + vt; end
                6'd1: begin wen = 1; wv = vs - vt; end
                6'd2: begin wen = 1; wv = vs & vt; end
                6'd3: begin wen = 1; wv = vs | vt; end
                6'd4: begin wen = 1; wv = ~vs; end
                6'd5: begin wen = 1; wv = ~vs + 16'd1; end
                6'd6: begin wen = 1; wv = vs << 1; end
                6'd7: begin wen = 1; wv = {vs[15], vs[15:1]}; end
                6'd25: npc = vs;                                   // JPR
                6'd26: begin wen = 1; wv = PC + 16'd1; npc = vs; end // JRL
                default: ;
            endcase
        end else begin
            wa = rt;
            case (op)
                4'd4: begin wen = 1; wv = vs + simm; end           // ADI
                4'd5: begin wen = 1; wv = vs | simm; end           // ORI
                4'd6: begin wen = 1; wv = {IR[7:0], 8'd0}; end     // LHI
                4'd0: if (vs != vt) npc = PC + simm;               // BNE
                4'd1: if (vs == vt) npc = PC + simm;               // BEQ
                4'd2: if ($signed(vs) > 0) npc = PC + simm;        // BGZ
                4'd3: if ($signed(vs) < 0) npc = PC + simm;        // BLZ
                4'd9: npc = {PC[15:12], IR[11:0]};                 // JMP
                4'd10: begin wen = 1; wa = 2'd3; wv = PC + 16'd1; npc = {PC[15:12], IR[11:0]}; end // JAL
                default: ;
            endcase
        end
    end

    task automatic wr(input [1:0] a, input [15:0] v);
        case (a) 2'd0: R0 <= v; 2'd1: R1 <= v; 2'd2: R2 <= v; default: R3 <= v; endcase
    endtask

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            st <= S_FETCH; PC <= 16'd0; IR <= 16'd0; n_inst <= 16'd0;
            R0 <= 16'd0; R1 <= 16'd0; R2 <= 16'd0; R3 <= 16'd0;
        end else begin
            case (st)
                S_FETCH: if (inputReady) begin IR <= data; st <= S_EXEC; end
                S_EXEC: begin
                    if (is_hlt) st <= S_HALT;
                    else if (is_mem) st <= S_MEM;
                    else begin
                        if (wen) wr(wa, wv);
                        PC <= npc; n_inst <= n_inst + 16'd1; st <= S_FETCH;
                    end
                end
                S_MEM: if (inputReady) begin
                    if (is_lwd) wr(rt, data);
                    PC <= PC + 16'd1; n_inst <= n_inst + 16'd1; st <= S_FETCH;
                end
                default: ;
            endcase
        end
    end

    assign readM       = reset_n && (st == S_FETCH || (st == S_MEM && is_lwd));
    assign address     = !reset_n ? 16'hxxxx : (st == S_HALT) ? 16'hxxxx : (st == S_MEM) ? maddr : PC;
    assign num_inst    = !reset_n ? 16'd0 : (st == S_HALT) ? 16'hxxxx : n_inst;
    assign data        = (reset_n && st == S_MEM && is_swd) ? vt : 16'bz;
    assign output_port = (reset_n && st == S_EXEC && is_wwd) ? vs : 16'bz;
endmodule
