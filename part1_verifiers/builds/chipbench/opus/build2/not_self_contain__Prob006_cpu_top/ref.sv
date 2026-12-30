`timescale 1 ps/1 ps
// Reference: simplified 16-bit multi-cycle CPU (TSC-like ISA).
// Timing of an instruction without memory access:
//   FETCH: readM=1, address=PC, wait for a rising edge with inputReady=1, which captures the
//          instruction from the data bus
//   EXEC : one cycle, readM=0, address=PC, output_port=RF[rs] for WWD (16'bz otherwise);
//          the next rising edge writes the register file, updates PC and num_inst and starts
//          the next fetch (readM=1, address=nextPC)
// reset_n: asynchronous, active low: PC=0, num_inst=0, RF=0, readM=0; fetch of address 0
//          starts (readM=1) as soon as reset_n is high.
// Branch target = PC + sext(imm8); JMP/JAL target = {PC[15:12], instr[11:0]};
// JAL: R3 = PC+1; JRL: RF[rd] = PC+1, PC = RF[rs]; JPR: PC = RF[rs] (no register write).
// BGZ/BLZ compare RF[rs] as a signed number. LWD/SWD use an extra memory cycle (not
// exercised by the testbench: the interface has no write strobe).
module RefModule (
    output wire        readM,
    output wire [15:0] address,
    inout  wire [15:0] data,
    input  wire        inputReady,
    input  wire        reset_n,
    input  wire        clk,
    output reg  [15:0] num_inst,
    output wire [15:0] output_port
);
    localparam logic [1:0] S_IF = 2'd0, S_EX = 2'd1, S_MEM = 2'd2, S_WB = 2'd3;

    reg  [1:0]  state;
    reg  [15:0] pc, ir, mdr;
    reg  [15:0] rf0, rf1, rf2, rf3;

    wire [3:0]  op   = ir[15:12];
    wire [1:0]  rs   = ir[11:10];
    wire [1:0]  rt   = ir[9:8];
    wire [1:0]  rd   = ir[7:6];
    wire [5:0]  func = ir[5:0];
    wire [15:0] simm = {{8{ir[7]}}, ir[7:0]};

    // register file read ports (explicit muxes: always re-evaluated when any register changes)
    wire [15:0] A = (rs == 2'd0) ? rf0 : (rs == 2'd1) ? rf1 : (rs == 2'd2) ? rf2 : rf3;
    wire [15:0] B = (rt == 2'd0) ? rf0 : (rt == 2'd1) ? rf1 : (rt == 2'd2) ? rf2 : rf3;

    reg        wr_en, halt, wwd;
    reg [1:0]  wr_addr;
    reg [15:0] wr_data, next_pc;

    always @* begin
        wr_en = 1'b0; wr_addr = rt; wr_data = 16'd0; next_pc = pc + 16'd1; halt = 1'b0; wwd = 1'b0;
        case (op)
            4'd15: case (func)
                6'd0: begin wr_en = 1'b1; wr_addr = rd; wr_data = A + B; end
                6'd1: begin wr_en = 1'b1; wr_addr = rd; wr_data = A - B; end
                6'd2: begin wr_en = 1'b1; wr_addr = rd; wr_data = A & B; end
                6'd3: begin wr_en = 1'b1; wr_addr = rd; wr_data = A | B; end
                6'd4: begin wr_en = 1'b1; wr_addr = rd; wr_data = ~A; end
                6'd5: begin wr_en = 1'b1; wr_addr = rd; wr_data = ~A + 16'd1; end
                6'd6: begin wr_en = 1'b1; wr_addr = rd; wr_data = A << 1; end
                6'd7: begin wr_en = 1'b1; wr_addr = rd; wr_data = {A[15], A[15:1]}; end
                6'd25: next_pc = A;                                                    // JPR
                6'd26: begin wr_en = 1'b1; wr_addr = rd; wr_data = pc + 16'd1; next_pc = A; end // JRL
                6'd28: wwd = 1'b1;                                                     // WWD
                6'd29: halt = 1'b1;                                                    // HLT
                default: ;                                                             // RWD/ENI/DSI
            endcase
            4'd4: begin wr_en = 1'b1; wr_data = A + simm; end                          // ADI
            4'd5: begin wr_en = 1'b1; wr_data = A | simm; end                          // ORI
            4'd6: begin wr_en = 1'b1; wr_data = {ir[7:0], 8'd0}; end                   // LHI
            4'd0: if (A != B) next_pc = pc + simm;                                     // BNE
            4'd1: if (A == B) next_pc = pc + simm;                                     // BEQ
            4'd2: if ($signed(A) > 0) next_pc = pc + simm;                             // BGZ
            4'd3: if ($signed(A) < 0) next_pc = pc + simm;                             // BLZ
            4'd9: next_pc = {pc[15:12], ir[11:0]};                                     // JMP
            4'd10: begin wr_en = 1'b1; wr_addr = 2'd3; wr_data = pc + 16'd1;          // JAL
                         next_pc = {pc[15:12], ir[11:0]}; end
            default: ;                                                                 // LWD/SWD
        endcase
    end

    assign readM       = reset_n && ((state == S_IF) || (state == S_MEM && op == 4'd7));
    assign address     = (state == S_MEM) ? (A + simm) : pc;
    assign data        = (state == S_MEM && op == 4'd8) ? B : 16'bz;
    assign output_port = (state == S_EX && wwd) ? A : 16'bz;

    task automatic rf_write(input [1:0] a, input [15:0] v);
        case (a)
            2'd0: rf0 <= v;
            2'd1: rf1 <= v;
            2'd2: rf2 <= v;
            default: rf3 <= v;
        endcase
    endtask

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state <= S_IF; pc <= 16'd0; num_inst <= 16'd0;
            rf0 <= 16'd0; rf1 <= 16'd0; rf2 <= 16'd0; rf3 <= 16'd0;
        end else begin
            case (state)
                S_IF: if (inputReady) begin ir <= data; state <= S_EX; end
                S_EX: begin
                    if (op == 4'd7 || op == 4'd8) state <= S_MEM;
                    else if (!halt) begin
                        if (wr_en) rf_write(wr_addr, wr_data);
                        pc <= next_pc;
                        num_inst <= num_inst + 16'd1;
                        state <= S_IF;
                    end
                end
                S_MEM: if (inputReady) begin
                    if (op == 4'd7) mdr <= data;
                    state <= S_WB;
                end
                default: begin // S_WB
                    if (op == 4'd7) rf_write(rt, mdr);
                    pc <= pc + 16'd1;
                    num_inst <= num_inst + 16'd1;
                    state <= S_IF;
                end
            endcase
        end
    end
endmodule
