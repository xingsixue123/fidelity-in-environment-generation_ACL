// Reference model of the simplified 16-bit multi-cycle CPU.
// Own copies of the provided Control / RF / ALU modules (named Ref_*) are used so that the reference does not
// depend on the candidate's copies (the testbench separately requires the provided modules to exist).
//
// Timing (all state changes on the rising edge of clk, reset_n is asynchronous active low):
//   FETCH : readM=1, address=PC; the edge that samples inputReady=1 captures data into IR  -> EXEC
//   EXEC  : readM=0, address=PC; RF/ALU work combinationally on IR; output_port=ReadData1 for WWD (else 16'bz).
//           At the next edge: RF write, PC<=nextPC, num_inst<=num_inst+1, -> FETCH (readM=1, address=nextPC).
//   LWD/SWD (not graded): EXEC -> MEM (address=rs+imm; LWD readM=1 until inputReady, then one WB cycle;
//           SWD one cycle with readM=0 and rt driven on data) -> FETCH.
//   HLT (not graded): counted in num_inst, then fetching stops (readM=0, address=PC) until reset.
//   While reset_n is low: PC=0, num_inst=0, readM=0, output_port=z; readM rises as soon as reset_n is high.

module Ref_Control(
    input [3:0] opcode,
    input [5:0] func,
    output RegDst,
    output Jump,
    output Branch,
    output MemRead,
    output MemtoReg,
    output reg [3:0] ALUOp,
    output MemWrite,
    output ALUSrc,
    output RegWrite,
    output OpenPort
    );
    localparam [5:0] F_WWD = 6'd28;
    localparam [3:0] O_LWD = 4'd7, O_SWD = 4'd8, O_BNE = 4'd0, O_BEQ = 4'd1, O_BGZ = 4'd2, O_BLZ = 4'd3,
                     O_JMP = 4'd9, O_JAL = 4'd10, O_R = 4'd15, O_ADI = 4'd4, O_ORI = 4'd5, O_LHI = 4'd6;
    assign RegDst = (opcode==O_R);
    assign Jump = (opcode==O_JMP || opcode==O_JAL);
    assign Branch = (opcode==O_BEQ || opcode==O_BNE || opcode==O_BGZ || opcode==O_BLZ);
    assign MemRead = (opcode==O_LWD || opcode==O_SWD);
    assign MemtoReg = (opcode==O_LWD);
    assign MemWrite = (opcode==O_SWD);
    assign ALUSrc = !(opcode==O_R || opcode==O_BEQ || opcode==O_BNE);
    assign RegWrite = !(opcode==O_SWD || opcode==O_BEQ || opcode==O_BNE || opcode==O_BGZ || opcode==O_BLZ || opcode==O_JMP || func==F_WWD);
    assign OpenPort = (opcode==O_R & func==F_WWD);

    always @(*) begin
        if (opcode==O_R & func<8) ALUOp = func[3:0];
        else if (opcode==O_ADI || opcode==O_LWD || opcode==O_SWD) ALUOp = 0;
        else if (opcode==O_ORI) ALUOp = 3;
        else if (opcode==O_LHI) ALUOp = 8;
        else if (opcode==O_BNE) ALUOp = 9;
        else if (opcode==O_BEQ) ALUOp = 10;
        else if (opcode==O_BGZ) ALUOp = 11;
        else if (opcode==O_BLZ) ALUOp = 12;
        else ALUOp = 15;
    end
endmodule

module Ref_RF(
    input write,
    input clk,
    input reset_n,
    input [1:0] addr1,
    input [1:0] addr2,
    input [1:0] addr3,
    output [15:0] data1,
    output [15:0] data2,
    input [15:0] data3
    );
    reg [63:0] register;
    always @(posedge clk, negedge reset_n) begin
        if (!reset_n) register <= 64'b0;
        else if (write) register[16*addr3+: 16] <= data3;
    end
    assign data1 = register[16*addr1+: 16];
    assign data2 = register[16*addr2+: 16];
endmodule

module Ref_ALU(
    input signed [15:0] A,
    input signed [15:0] B,
    input [3:0] OP,
    output reg [15:0] C,
    output bcond
    );
    always @(*) begin
        case (OP)
            0:  C = A + B;
            1:  C = A - B;
            2:  C = A & B;
            3:  C = A | B;
            4:  C = ~A;
            5:  C = ~A + 1'b1;
            6:  C = A << 1;
            7:  C = A >>> 1;
            8:  C = {B[7:0], 8'b0};
            9:  C = A - B;
            10: C = A - B;
            11: C = A;
            12: C = A;
            default: C = 16'bz;
        endcase
    end
    assign bcond = OP==9  ? (C!=0) :
                   OP==10 ? (C==0) :
                   OP==11 ? (C>0)  :
                   OP==12 ? (C<0)  : 0;
endmodule

module RefModule(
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
    reg [15:0] pc, ir, dataReg, ninst;

    wire [3:0] opcode = ir[15:12];
    wire [1:0] rs     = ir[11:10];
    wire [1:0] rt     = ir[9:8];
    wire [1:0] rdr    = ir[7:6];
    wire [7:0] imm    = ir[7:0];
    wire [5:0] func   = ir[5:0];
    wire [15:0] simm  = {{8{imm[7]}}, imm};

    wire RegDst, Jump, Branch, MemRead, MemtoReg, MemWrite, ALUSrc, RegWrite, OpenPort;
    wire [3:0] ALUOp;
    Ref_Control ctrl (.opcode(opcode), .func(func), .RegDst(RegDst), .Jump(Jump), .Branch(Branch),
                      .MemRead(MemRead), .MemtoReg(MemtoReg), .ALUOp(ALUOp), .MemWrite(MemWrite),
                      .ALUSrc(ALUSrc), .RegWrite(RegWrite), .OpenPort(OpenPort));

    wire [15:0] rd1, rd2, aluC, aluB;
    wire        bcond;
    reg         rf_we;
    reg  [1:0]  rf_wa;
    reg  [15:0] rf_wd;
    assign aluB = ALUSrc ? simm : rd2;

    Ref_ALU alu (.A(rd1), .B(aluB), .OP(ALUOp), .C(aluC), .bcond(bcond));
    Ref_RF  rf  (.write(rf_we), .clk(clk), .reset_n(reset_n), .addr1(rs), .addr2(rt), .addr3(rf_wa),
                 .data1(rd1), .data2(rd2), .data3(rf_wd));

    wire is_r   = (opcode == 4'd15);
    wire is_lwd = (opcode == 4'd7);
    wire is_swd = (opcode == 4'd8);
    wire is_jal = (opcode == 4'd10);
    wire is_jpr = is_r && (func == 6'd25);
    wire is_jrl = is_r && (func == 6'd26);
    wire is_hlt = is_r && (func == 6'd29);

    wire [15:0] pc_plus1 = pc + 16'd1;
    wire [15:0] next_pc  = Jump                 ? {pc[15:12], ir[11:0]} :
                           (is_jpr || is_jrl)   ? rd1 :
                           (Branch && bcond)    ? (pc + simm) :
                                                  pc_plus1;

    // register file write port
    always @(*) begin
        rf_we = 1'b0; rf_wa = RegDst ? rdr : rt; rf_wd = aluC;
        if (state == S_EXEC) begin
            if (is_jal)                       begin rf_we = 1'b1; rf_wa = 2'd3; rf_wd = pc_plus1; end
            else if (is_jrl)                  begin rf_we = 1'b1; rf_wa = rdr;  rf_wd = pc_plus1; end
            else if (is_lwd || is_swd)        rf_we = 1'b0;
            else if (is_jpr || is_hlt)        rf_we = 1'b0;
            else if (is_r && (func >= 6'd27 && func <= 6'd31)) rf_we = 1'b0;   // RWD/WWD/HLT/ENI/DSI: no register write modelled
            else                              rf_we = RegWrite;
        end else if (state == S_WB) begin
            rf_we = RegWrite; rf_wa = rt; rf_wd = dataReg;
        end
    end

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state <= S_FETCH; pc <= 16'd0; ir <= 16'd0; dataReg <= 16'd0; ninst <= 16'd0;
        end else begin
            case (state)
                S_FETCH: if (inputReady) begin ir <= data; state <= S_EXEC; end
                S_EXEC: begin
                    if (is_hlt) begin ninst <= ninst + 16'd1; state <= S_HALT; end
                    else if (is_lwd || is_swd) state <= S_MEM;
                    else begin pc <= next_pc; ninst <= ninst + 16'd1; state <= S_FETCH; end
                end
                S_MEM: begin
                    if (is_lwd) begin
                        if (inputReady) begin dataReg <= data; state <= S_WB; end
                    end else begin
                        pc <= pc_plus1; ninst <= ninst + 16'd1; state <= S_FETCH;
                    end
                end
                S_WB: begin pc <= pc_plus1; ninst <= ninst + 16'd1; state <= S_FETCH; end
                default: ;
            endcase
        end
    end

    assign readM       = reset_n & ((state == S_FETCH) | ((state == S_MEM) & is_lwd));
    assign address     = (state == S_MEM) ? aluC : pc;
    assign data        = ((state == S_MEM) && is_swd) ? rd2 : 16'bz;
    assign num_inst    = ninst;
    assign output_port = ((state == S_EXEC) && OpenPort) ? rd1 : 16'bz;
endmodule
