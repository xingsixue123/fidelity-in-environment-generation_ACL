// Reference model: simplified 16-bit multi-cycle CPU (behavioural; the provided Control/RF/ALU
// modules belong to the design and are not defined here).
//
// Timing (non-memory instructions, as specified):
//   FETCH : readM=1, address=PC; the instruction is captured at the rising clk edge at which
//           inputReady=1.
//   EXEC  : one cycle, readM=0, address=PC, output_port=R[rs] for WWD (16'bz otherwise);
//           the next edge writes the register file, updates PC and num_inst and starts the next
//           fetch (readM=1, address=nextPC).
//   reset_n (async, active low): PC=0, num_inst=0, registers=0, readM=0; the fetch of address 0
//           starts as soon as reset_n is high. address is not specified during reset ('x).
// Semantics (instruction list of the specification):
//   branches: nextPC = PC + sext(imm) when taken, else PC+1; JMP/JAL: {PC[15:12], target};
//   JAL: R3 = PC+1; JRL: rd = PC+1, PC = rs; JPR: PC = rs (no register write);
//   BGZ/BLZ: signed comparison of rs with 0; immediates are sign-extended.
// Not exercised by the testbench (timing not specified): LWD (EXEC, then memory read cycles with
// readM=1/address=ALU result until inputReady, then one write-back cycle), SWD (EXEC, then one
// cycle driving data with R[rt]), HLT (stops fetching), RWD/ENI/DSI (no operation).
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
    localparam [2:0] S_FETCH = 3'd0, S_EXEC = 3'd1, S_MEM = 3'd2, S_WB = 3'd3, S_SWD = 3'd4, S_HALT = 3'd5;

    reg  [2:0]  state;
    reg  [15:0] PC, IR, nI, dataReg;
    reg  [15:0] R0, R1, R2, R3;

    wire [3:0]  opcode = IR[15:12];
    wire [1:0]  rs = IR[11:10], rt = IR[9:8], rd = IR[7:6];
    wire [7:0]  imm = IR[7:0];
    wire [5:0]  func = IR[5:0];
    wire [15:0] simm = {{8{imm[7]}}, imm};

    wire [15:0] A = (rs == 2'd0) ? R0 : (rs == 2'd1) ? R1 : (rs == 2'd2) ? R2 : R3;
    wire [15:0] B = (rt == 2'd0) ? R0 : (rt == 2'd1) ? R1 : (rt == 2'd2) ? R2 : R3;

    wire is_R   = (opcode == 4'd15);
    wire is_WWD = is_R && (func == 6'd28);
    wire is_LWD = (opcode == 4'd7);
    wire is_SWD = (opcode == 4'd8);
    wire is_HLT = is_R && (func == 6'd29);

    reg        we;
    reg [1:0]  waddr;
    reg [15:0] wdata, nextPC, alu;

    always @(*) begin
        we = 1'b0; waddr = 2'd0; wdata = 16'h0; alu = 16'h0;
        nextPC = PC + 16'd1;
        case (opcode)
            4'd15: begin
                case (func)
                    6'd0: alu = A + B;
                    6'd1: alu = A - B;
                    6'd2: alu = A & B;
                    6'd3: alu = A | B;
                    6'd4: alu = ~A;
                    6'd5: alu = ~A + 16'd1;
                    6'd6: alu = A << 1;
                    6'd7: alu = $signed(A) >>> 1;
                    default: alu = 16'h0;
                endcase
                if (func < 6'd8) begin we = 1'b1; waddr = rd; wdata = alu; end
                if (func == 6'd25) nextPC = A;                                          // JPR
                if (func == 6'd26) begin nextPC = A; we = 1'b1; waddr = rd; wdata = PC + 16'd1; end  // JRL
            end
            4'd4: begin alu = A + simm;        we = 1'b1; waddr = rt; wdata = alu; end   // ADI
            4'd5: begin alu = A | simm;        we = 1'b1; waddr = rt; wdata = alu; end   // ORI
            4'd6: begin alu = {imm, 8'h00};    we = 1'b1; waddr = rt; wdata = alu; end   // LHI
            4'd7: begin alu = A + simm; end                                              // LWD
            4'd8: begin alu = A + simm; end                                              // SWD
            4'd0: if (A != B)                nextPC = PC + simm;                         // BNE
            4'd1: if (A == B)                nextPC = PC + simm;                         // BEQ
            4'd2: if ($signed(A) > 0)        nextPC = PC + simm;                         // BGZ
            4'd3: if ($signed(A) < 0)        nextPC = PC + simm;                         // BLZ
            4'd9:  nextPC = {PC[15:12], IR[11:0]};                                       // JMP
            4'd10: begin nextPC = {PC[15:12], IR[11:0]}; we = 1'b1; waddr = 2'd3; wdata = PC + 16'd1; end // JAL
            default: ;
        endcase
    end

    task automatic rf_write(input [1:0] a, input [15:0] v);
        case (a) 2'd0: R0 <= v; 2'd1: R1 <= v; 2'd2: R2 <= v; default: R3 <= v; endcase
    endtask

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state <= S_FETCH;
            PC <= 16'h0; nI <= 16'h0;
            R0 <= 16'h0; R1 <= 16'h0; R2 <= 16'h0; R3 <= 16'h0;
        end else begin
            case (state)
                S_FETCH: if (inputReady) begin IR <= data; state <= S_EXEC; end
                S_EXEC: begin
                    if (is_LWD)      state <= S_MEM;
                    else if (is_SWD) state <= S_SWD;
                    else if (is_HLT) state <= S_HALT;
                    else begin
                        if (we) rf_write(waddr, wdata);
                        PC <= nextPC; nI <= nI + 16'd1; state <= S_FETCH;
                    end
                end
                S_MEM: if (inputReady) begin dataReg <= data; state <= S_WB; end
                S_WB:  begin rf_write(rt, dataReg); PC <= PC + 16'd1; nI <= nI + 16'd1; state <= S_FETCH; end
                S_SWD: begin PC <= PC + 16'd1; nI <= nI + 16'd1; state <= S_FETCH; end
                default: ;   // S_HALT
            endcase
        end
    end

    assign readM       = reset_n && (state == S_FETCH || state == S_MEM);
    assign address     = !reset_n ? 16'hxxxx : (state == S_MEM || state == S_SWD) ? alu : PC;
    assign data        = (reset_n && state == S_SWD) ? B : 16'hzzzz;
    assign num_inst    = nI;
    assign output_port = (reset_n && state == S_EXEC && is_WWD) ? A : 16'hzzzz;
endmodule
