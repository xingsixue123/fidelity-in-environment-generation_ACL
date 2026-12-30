// Reference model: simplified 16-bit multi-cycle CPU.
// Helper modules Ref_Control / Ref_RF / Ref_ALU are behavioural copies of the provided Control / RF / ALU
// (macros replaced by their numeric values).
//
// Cycle structure (state, outputs):
//   FETCH : readM=1, address=PC; on inputReady the instruction on `data` is captured -> EXEC
//   EXEC  : readM=0, address=PC; (WWD: output_port=ReadData1).  Non-memory instruction: at the next edge the register file is written,
//           PC<=nextPC, num_inst++ and the next FETCH starts.  LWD/SWD: -> MEM
//   MEM   : readM=1, address=ALUResult (SWD: data bus driven with ReadData2); on inputReady (LWD: dataReg<=data) -> WB
//   WB    : readM=0; at the next edge register write / PC / num_inst update and the next FETCH starts.
module Ref_Control(
    input [3:0] opcode, input [5:0] func,
    output RegDst, output Jump, output Branch, output MemRead, output MemtoReg,
    output reg [3:0] ALUOp, output MemWrite, output ALUSrc, output RegWrite, output OpenPort);
    assign RegDst = (opcode==4'd15);
    assign Jump = (opcode==4'd9 || opcode==4'd10);
    assign Branch = (opcode==4'd1 || opcode==4'd0 || opcode==4'd2 || opcode==4'd3);
    assign MemRead = (opcode==4'd7 || opcode==4'd8);
    assign MemtoReg = (opcode==4'd7);
    assign MemWrite = (opcode==4'd8);
    assign ALUSrc = !(opcode==4'd15 || opcode==4'd1 || opcode==4'd0);
    assign RegWrite = !(opcode==4'd8 || opcode==4'd1 || opcode==4'd0 || opcode==4'd2 || opcode==4'd3 || opcode==4'd9 || func==6'd28);
    assign OpenPort = (opcode==4'd15 & func==6'd28);
    always @(*) begin
        if (opcode==4'd15 & func<8) ALUOp = func[3:0];
        else if (opcode==4'd4 || opcode==4'd7 || opcode==4'd8) ALUOp = 0;
        else if (opcode==4'd5) ALUOp = 3;
        else if (opcode==4'd6) ALUOp = 8;
        else if (opcode==4'd0) ALUOp = 9;
        else if (opcode==4'd1) ALUOp = 10;
        else if (opcode==4'd2) ALUOp = 11;
        else if (opcode==4'd3) ALUOp = 12;
        else ALUOp = 15;
    end
endmodule

module Ref_RF(
    input write, input clk, input reset_n,
    input [1:0] addr1, input [1:0] addr2, input [1:0] addr3,
    output [15:0] data1, output [15:0] data2, input [15:0] data3);
    reg [63:0] register;
    always @(posedge clk, negedge reset_n) begin
        if (!reset_n) register <= 64'b0;
        else if (write) register[16*addr3+: 16] <= data3;
    end
    assign data1 = register[16*addr1+: 16];
    assign data2 = register[16*addr2+: 16];
endmodule

module Ref_ALU(
    input signed [15:0] A, input signed [15:0] B, input [3:0] OP,
    output reg [15:0] C, output bcond);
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
    output readM,
    output [15:0] address,
    inout  [15:0] data,
    input  inputReady,
    input  reset_n,
    input  clk,
    output reg [15:0] num_inst,
    output [15:0] output_port);

    localparam S_FETCH = 2'd0, S_EXEC = 2'd1, S_MEM = 2'd2, S_WB = 2'd3;
    reg [1:0]  state;
    reg [15:0] PC, IR, dataReg;

    wire [3:0] opcode = IR[15:12];
    wire [1:0] rs = IR[11:10], rt = IR[9:8], rd = IR[7:6];
    wire [7:0] imm = IR[7:0];
    wire [5:0] func = IR[5:0];
    wire [15:0] simm = {{8{imm[7]}}, imm};

    wire RegDst, Jump, Branch, MemRead, MemtoReg, MemWrite, ALUSrc, RegWrite, OpenPort;
    wire [3:0] ALUOp;
    Ref_Control ctl(.opcode(opcode), .func(func), .RegDst(RegDst), .Jump(Jump), .Branch(Branch), .MemRead(MemRead),
                    .MemtoReg(MemtoReg), .ALUOp(ALUOp), .MemWrite(MemWrite), .ALUSrc(ALUSrc), .RegWrite(RegWrite), .OpenPort(OpenPort));

    wire isR   = (opcode == 4'd15);
    wire isJPR = isR && (func == 6'd25);
    wire isJRL = isR && (func == 6'd26);
    wire isJAL = (opcode == 4'd10);

    wire [15:0] rd1, rd2, aluC;
    wire bcond;
    wire [15:0] wdata = (isJAL || isJRL) ? (PC + 16'd1) : (MemtoReg ? dataReg : aluC);
    wire [1:0]  waddr = isJAL ? 2'd3 : (RegDst ? rd : rt);
    wire wr_phase = (state == S_WB) || (state == S_EXEC && !MemRead);
    wire rf_we = wr_phase && RegWrite && !isJPR;

    Ref_RF rf(.write(rf_we), .clk(clk), .reset_n(reset_n), .addr1(rs), .addr2(rt), .addr3(waddr),
              .data1(rd1), .data2(rd2), .data3(wdata));
    Ref_ALU alu(.A(rd1), .B(ALUSrc ? simm : rd2), .OP(ALUOp), .C(aluC), .bcond(bcond));

    wire [15:0] nextPC = Jump ? {PC[15:12], IR[11:0]} :
                         (isJPR || isJRL) ? rd1 :
                         (Branch && bcond) ? (PC + simm) : (PC + 16'd1);

    assign readM    = reset_n && (state == S_FETCH || state == S_MEM);
    assign address  = (state == S_MEM) ? aluC : PC;
    assign data     = (state == S_MEM && MemWrite) ? rd2 : 16'bz;
    assign output_port = (state == S_EXEC && OpenPort) ? rd1 : 16'bz;

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state <= S_FETCH; PC <= 16'd0; IR <= 16'd0; dataReg <= 16'd0; num_inst <= 16'd0;
        end else begin
            case (state)
                S_FETCH: if (inputReady) begin IR <= data; state <= S_EXEC; end
                S_EXEC:  if (MemRead) state <= S_MEM;
                         else begin PC <= nextPC; num_inst <= num_inst + 16'd1; state <= S_FETCH; end
                S_MEM:   if (inputReady) begin if (!MemWrite) dataReg <= data; state <= S_WB; end
                S_WB:    begin PC <= nextPC; num_inst <= num_inst + 16'd1; state <= S_FETCH; end
            endcase
        end
    end
endmodule
