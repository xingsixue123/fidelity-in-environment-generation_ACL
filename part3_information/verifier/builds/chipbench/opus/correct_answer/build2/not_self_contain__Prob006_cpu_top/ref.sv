// Reference model of the simplified 16-bit multi-cycle CPU (self-contained: does not use the
// candidate-provided Control / RF / ALU modules).
//  FETCH : readM=1, address=PC; the edge with inputReady=1 captures the instruction.
//  EXEC  : one cycle, readM=0, address=PC; output_port=rs value for WWD.
//          Non-memory instruction: next edge writes the RF, PC<=nextPC, num_inst++, back to FETCH.
//          LWD/SWD: next edge -> MEM. HLT: next edge -> HALT (stays there).
//  MEM   : address=rs+simm; LWD: readM=1 and the edge with inputReady=1 writes rt from the bus;
//          SWD: data bus driven with rt and the edge with inputReady=1 completes the store;
//          that edge also does PC<=PC+1, num_inst++, back to FETCH.
// reset_n: asynchronous, PC/num_inst/registers 0, readM=0 while low.
module RefModule (
    output        readM,
    output [15:0] address,
    inout  [15:0] data,
    input         inputReady,
    input         reset_n,
    input         clk,
    output reg [15:0] num_inst,
    output [15:0] output_port
);
    localparam [1:0] S_FETCH = 2'd0, S_EXEC = 2'd1, S_MEM = 2'd2, S_HALT = 2'd3;

    reg [1:0]  state;
    reg [15:0] PC, IR;
    reg [15:0] R0, R1, R2, R3;

    wire [3:0]  op   = IR[15:12];
    wire [5:0]  fn   = IR[5:0];
    wire [1:0]  rs   = IR[11:10];
    wire [1:0]  rt   = IR[9:8];
    wire [1:0]  rd   = IR[7:6];
    wire [15:0] simm = {{8{IR[7]}}, IR[7:0]};

    function automatic [15:0] rget(input [1:0] a, input [15:0] r0, input [15:0] r1, input [15:0] r2, input [15:0] r3);
        case (a) 2'd0: rget = r0; 2'd1: rget = r1; 2'd2: rget = r2; default: rget = r3; endcase
    endfunction

    wire [15:0] A = rget(rs, R0, R1, R2, R3);
    wire [15:0] B = rget(rt, R0, R1, R2, R3);

    wire isR   = (op == 4'd15);
    wire isLWD = (op == 4'd7);
    wire isSWD = (op == 4'd8);
    wire isHLT = isR && (fn == 6'd29);
    wire isWWD = isR && (fn == 6'd28);

    // execute: register write and next PC for non-memory instructions
    reg        wen;
    reg [1:0]  wa;
    reg [15:0] wv, npc;
    always @(*) begin
        wen = 1'b0; wa = rt; wv = 16'd0; npc = PC + 16'd1;
        case (op)
            4'd0: if (A != B) npc = PC + simm;                       // BNE
            4'd1: if (A == B) npc = PC + simm;                       // BEQ
            4'd2: if ($signed(A) > 0) npc = PC + simm;               // BGZ
            4'd3: if ($signed(A) < 0) npc = PC + simm;               // BLZ
            4'd4: begin wen = 1'b1; wv = A + simm; end               // ADI
            4'd5: begin wen = 1'b1; wv = A | simm; end               // ORI
            4'd6: begin wen = 1'b1; wv = {IR[7:0], 8'h00}; end       // LHI
            4'd9: npc = {PC[15:12], IR[11:0]};                       // JMP
            4'd10: begin npc = {PC[15:12], IR[11:0]}; wen = 1'b1; wa = 2'd3; wv = PC + 16'd1; end  // JAL
            4'd15: begin
                wa = rd;
                case (fn)
                    6'd0: begin wen = 1'b1; wv = A + B; end
                    6'd1: begin wen = 1'b1; wv = A - B; end
                    6'd2: begin wen = 1'b1; wv = A & B; end
                    6'd3: begin wen = 1'b1; wv = A | B; end
                    6'd4: begin wen = 1'b1; wv = ~A; end
                    6'd5: begin wen = 1'b1; wv = ~A + 16'd1; end
                    6'd6: begin wen = 1'b1; wv = A << 1; end
                    6'd7: begin wen = 1'b1; wv = {A[15], A[15:1]}; end
                    6'd25: npc = A;                                                // JPR
                    6'd26: begin npc = A; wen = 1'b1; wv = PC + 16'd1; end         // JRL
                    default: ;                                                     // WWD, HLT, ...
                endcase
            end
            default: ;
        endcase
    end

    wire        in_mem  = (state == S_MEM);
    wire [15:0] maddr   = A + simm;

    assign readM       = reset_n && ((state == S_FETCH) || (in_mem && isLWD));
    assign address     = in_mem ? maddr : PC;
    assign data        = (in_mem && isSWD) ? B : 16'bz;
    assign output_port = (state == S_EXEC && isWWD) ? A : 16'bz;

    task automatic rset(input [1:0] a, input [15:0] v);
        case (a) 2'd0: R0 <= v; 2'd1: R1 <= v; 2'd2: R2 <= v; default: R3 <= v; endcase
    endtask

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state <= S_FETCH; PC <= 16'd0; IR <= 16'd0; num_inst <= 16'd0;
            R0 <= 16'd0; R1 <= 16'd0; R2 <= 16'd0; R3 <= 16'd0;
        end else begin
            case (state)
                S_FETCH: if (inputReady) begin IR <= data; state <= S_EXEC; end
                S_EXEC: begin
                    if (isHLT) state <= S_HALT;
                    else if (isLWD || isSWD) state <= S_MEM;
                    else begin
                        if (wen) rset(wa, wv);
                        PC <= npc; num_inst <= num_inst + 16'd1; state <= S_FETCH;
                    end
                end
                S_MEM: if (inputReady) begin
                    if (isLWD) rset(rt, data);
                    PC <= PC + 16'd1; num_inst <= num_inst + 16'd1; state <= S_FETCH;
                end
                default: ;
            endcase
        end
    end
endmodule
