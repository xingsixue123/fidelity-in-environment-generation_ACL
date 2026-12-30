// Reference model of the simplified multi-cycle 16-bit CPU.
// Helper modules (copies of the provided Control/RF/ALU, renamed so that they cannot clash with the design's own copies)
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
    localparam [3:0] O_ADI = 4'd4, O_ORI = 4'd5, O_LHI = 4'd6, O_LWD = 4'd7, O_SWD = 4'd8, O_BNE = 4'd0,
                     O_BEQ = 4'd1, O_BGZ = 4'd2, O_BLZ = 4'd3, O_JMP = 4'd9, O_JAL = 4'd10, O_R = 4'd15;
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

module RefModule (
    output readM,
    output [15:0] address,
    inout  [15:0] data,
    input  inputReady,
    input  reset_n,
    input  clk,
    output reg [15:0] num_inst,
    output [15:0] output_port
);
    localparam FETCH = 2'd0, EXEC = 2'd1, MEM = 2'd2, WB = 2'd3;
    reg [1:0]  state;
    reg [15:0] PC, inst, dataReg;
    wire [3:0] opcode = inst[15:12];
    wire [1:0] rs = inst[11:10], rt = inst[9:8], rd = inst[7:6];
    wire [7:0] imm = inst[7:0];
    wire [5:0] func = inst[5:0];
    wire RegDst, Jump, Branch, MemRead, MemtoReg, MemWrite, ALUSrc, RegWrite, OpenPort;
    wire [3:0] ALUOp;
    Ref_Control ctl (.opcode(opcode), .func(func), .RegDst(RegDst), .Jump(Jump), .Branch(Branch), .MemRead(MemRead),
                     .MemtoReg(MemtoReg), .ALUOp(ALUOp), .MemWrite(MemWrite), .ALUSrc(ALUSrc), .RegWrite(RegWrite), .OpenPort(OpenPort));
    wire [15:0] rd1, rd2;
    wire [15:0] immx = {{8{imm[7]}}, imm};
    wire [15:0] aluB = ALUSrc ? immx : rd2;
    wire [15:0] ALUResult;
    wire bcond;
    Ref_ALU alu (.A(rd1), .B(aluB), .OP(ALUOp), .C(ALUResult), .bcond(bcond));
    wire is_jpr = (opcode == 4'd15 && func == 6'd25);
    wire is_jrl = (opcode == 4'd15 && func == 6'd26);
    wire is_jal = (opcode == 4'd10);
    wire is_lwd = (opcode == 4'd7);
    wire is_swd = (opcode == 4'd8);
    wire is_mem = is_lwd || is_swd;
    wire [1:0] waddr = is_jal ? 2'd3 : (RegDst ? rd : rt);
    wire [15:0] wdata = (is_jal || is_jrl) ? (PC + 16'd1) : (MemtoReg ? dataReg : ALUResult);
    wire reg_ok = RegWrite && !is_jpr && (opcode != 4'd15 || func < 6'd8 || is_jrl);
    wire wb_cycle = (state == EXEC && !is_mem) || (state == WB);
    Ref_RF rf (.write(wb_cycle && reg_ok), .clk(clk), .reset_n(reset_n), .addr1(rs), .addr2(rt), .addr3(waddr),
               .data1(rd1), .data2(rd2), .data3(wdata));
    wire [15:0] nextPC = (is_jpr || is_jrl) ? rd1 :
                         Jump ? {PC[15:12], inst[11:0]} :
                         (Branch && bcond) ? (PC + immx) : (PC + 16'd1);
    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state <= FETCH; PC <= 16'd0; inst <= 16'd0; dataReg <= 16'd0; num_inst <= 16'd0;
        end else begin
            case (state)
                FETCH: if (inputReady) begin inst <= data; state <= EXEC; end
                EXEC: begin
                    if (is_mem) state <= MEM;
                    else begin PC <= nextPC; num_inst <= num_inst + 16'd1; state <= FETCH; end
                end
                MEM: if (inputReady) begin dataReg <= data; state <= WB; end
                WB: begin PC <= PC + 16'd1; num_inst <= num_inst + 16'd1; state <= FETCH; end
            endcase
        end
    end
    assign readM = reset_n && (state == FETCH || (state == MEM && is_lwd));
    assign address = (state == MEM) ? ALUResult : PC;
    assign data = (state == MEM && is_swd) ? rd2 : 16'bz;
    assign output_port = (state == EXEC && OpenPort) ? rd1 : 16'bz;
endmodule
