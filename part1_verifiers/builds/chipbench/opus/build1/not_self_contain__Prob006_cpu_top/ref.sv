// Reference: multi-cycle 16-bit CPU (behavioural model of the spec + the provided Control/RF/ALU).
//  * reset_n low (asynchronous): PC = 0, num_inst = 0, registers = 0, readM = 0, output_port = z.
//  * FETCH: readM = 1, address = PC (readM rises as soon as reset_n is high). The instruction is
//    captured at the rising edge that samples inputReady = 1.
//  * EXECUTE (exactly one cycle, readM = 0, address = PC; output_port = R[rs] for WWD, else z);
//    the edge ending it writes the register file, updates PC and num_inst and starts the next fetch.
//  * nextPC: JMP/JAL {PC[15:12], target}; JPR/JRL R[rs]; taken branch PC + sext(imm); else PC + 1.
//  * JAL: R3 = PC + 1. JRL: R[rd] = PC + 1. ADI/ORI/LHI write rt, R-type ALU ops write rd.
//  * The CPU never drives the data bus (the test programs contain no SWD/LWD/RWD/HLT/ENI/DSI).
//  * Behaviour that depends on quirks of the provided modules or is unspecified is never exercised
//    by the test programs: the value written to rd by JPR (X here), ORI with a negative immediate,
//    BGZ/BLZ with a negative register, immediates/targets whose low 6 bits are 28.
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
    localparam FETCH = 1'b0, EXEC = 1'b1;
    reg        state;
    reg [15:0] pc, ir, ninst;
    reg [15:0] rf [0:3];

    wire [3:0]  op  = ir[15:12];
    wire [1:0]  rs  = ir[11:10];
    wire [1:0]  rt  = ir[9:8];
    wire [1:0]  rd  = ir[7:6];
    wire [5:0]  fn  = ir[5:0];
    wire [7:0]  imm = ir[7:0];
    wire [15:0] sx  = {{8{imm[7]}}, imm};
    wire [15:0] a   = rf[rs];
    wire [15:0] b   = rf[rt];

    reg        wen;
    reg [1:0]  wa;
    reg [15:0] wd, npc, oport;
    always @(*) begin
        wen = 1'b0; wa = 2'd0; wd = 16'd0; npc = pc + 16'd1; oport = 16'bz;
        case (op)
            4'd15: case (fn)
                6'd0:  begin wen = 1'b1; wa = rd; wd = a + b;  end
                6'd1:  begin wen = 1'b1; wa = rd; wd = a - b;  end
                6'd2:  begin wen = 1'b1; wa = rd; wd = a & b;  end
                6'd3:  begin wen = 1'b1; wa = rd; wd = a | b;  end
                6'd4:  begin wen = 1'b1; wa = rd; wd = ~a;     end
                6'd5:  begin wen = 1'b1; wa = rd; wd = ~a + 16'd1; end
                6'd6:  begin wen = 1'b1; wa = rd; wd = a << 1; end
                6'd7:  begin wen = 1'b1; wa = rd; wd = {a[15], a[15:1]}; end
                6'd25: begin npc = a; wen = 1'b1; wa = rd; wd = 16'bx; end          // JPR
                6'd26: begin npc = a; wen = 1'b1; wa = rd; wd = pc + 16'd1; end     // JRL
                6'd28: begin oport = a; end                                         // WWD
                default: begin npc = 16'bx; end                                     // not used
            endcase
            4'd4:  begin wen = 1'b1; wa = rt; wd = a + sx; end                      // ADI
            4'd5:  begin wen = 1'b1; wa = rt; wd = a | sx; end                      // ORI
            4'd6:  begin wen = 1'b1; wa = rt; wd = {imm, 8'd0}; end                 // LHI
            4'd0:  if (a != b) npc = pc + sx;                                       // BNE
            4'd1:  if (a == b) npc = pc + sx;                                       // BEQ
            4'd2:  if ($signed(a) > 0) npc = pc + sx;                               // BGZ
            4'd3:  if ($signed(a) < 0) npc = pc + sx;                               // BLZ
            4'd9:  npc = {pc[15:12], ir[11:0]};                                     // JMP
            4'd10: begin npc = {pc[15:12], ir[11:0]}; wen = 1'b1; wa = 2'd3; wd = pc + 16'd1; end // JAL
            default: npc = 16'bx;                                                   // not used
        endcase
    end

    integer i;
    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state <= FETCH; pc <= 16'd0; ninst <= 16'd0; ir <= 16'd0;
            for (i = 0; i < 4; i = i + 1) rf[i] <= 16'd0;
        end else if (state == FETCH) begin
            if (inputReady) begin ir <= data; state <= EXEC; end
        end else begin
            if (wen) rf[wa] <= wd;
            pc    <= npc;
            ninst <= ninst + 16'd1;
            state <= FETCH;
        end
    end

    assign readM       = reset_n & (state == FETCH);
    assign address     = pc;
    assign num_inst    = ninst;
    assign output_port = (reset_n && state == EXEC) ? oport : 16'bz;
    assign data        = 16'bz;
endmodule
