`define FUNC_ADD 6'd0
`define FUNC_SUB 6'd1
`define FUNC_AND 6'd2
`define FUNC_ORR 6'd3
`define FUNC_NOT 6'd4
`define FUNC_TCP 6'd5
`define FUNC_SHL 6'd6
`define FUNC_SHR 6'd7
`define FUNC_RWD 6'd27
`define FUNC_WWD 6'd28
`define FUNC_JPR 6'd25
`define FUNC_JRL 6'd26
`define FUNC_HLT 6'd29
`define FUNC_ENI 6'd30
`define FUNC_DSI 6'd31

`define OPCODE_ADI 4'd4
`define OPCODE_ORI 4'd5
`define OPCODE_LHI 4'd6
`define OPCODE_LWD 4'd7
`define OPCODE_SWD 4'd8
`define OPCODE_BNE 4'd0
`define OPCODE_BEQ 4'd1
`define OPCODE_BGZ 4'd2
`define OPCODE_BLZ 4'd3
`define OPCODE_JMP 4'd9
`define OPCODE_JAL 4'd10
`define OPCODE_R   4'd15

module Control(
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
    assign RegDst = (opcode==`OPCODE_R);
    assign Jump = (opcode==`OPCODE_JMP || opcode==`OPCODE_JAL);
    assign Branch = (opcode==`OPCODE_BEQ || opcode==`OPCODE_BNE || opcode==`OPCODE_BGZ || opcode==`OPCODE_BLZ);
    assign MemRead = (opcode==`OPCODE_LWD || opcode==`OPCODE_SWD);
    assign MemtoReg = (opcode==`OPCODE_LWD);
    assign MemWrite = (opcode==`OPCODE_SWD);
    assign ALUSrc = !(opcode==`OPCODE_R || opcode==`OPCODE_BEQ || opcode==`OPCODE_BNE);
    assign RegWrite = !(opcode==`OPCODE_SWD || opcode==`OPCODE_BEQ || opcode==`OPCODE_BNE || opcode==`OPCODE_BGZ || opcode==`OPCODE_BLZ || opcode==`OPCODE_JMP || func==`FUNC_WWD);
    assign OpenPort = (opcode==`OPCODE_R & func==`FUNC_WWD);
    always @(*) begin
        if (opcode==`OPCODE_R & func<8) ALUOp = func[3:0];
        else if (opcode==`OPCODE_ADI || opcode==`OPCODE_LWD || opcode==`OPCODE_SWD) ALUOp = 0;
        else if (opcode==`OPCODE_ORI) ALUOp = 3;
        else if (opcode==`OPCODE_LHI) ALUOp = 8;
        else if (opcode==`OPCODE_BNE) ALUOp = 9;
        else if (opcode==`OPCODE_BEQ) ALUOp = 10;
        else if (opcode==`OPCODE_BGZ) ALUOp = 11;
        else if (opcode==`OPCODE_BLZ) ALUOp = 12;
        else ALUOp = 15;
    end
endmodule

module RF(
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

module ALU(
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

module TopModule(
    output reg readM,
    output reg [15:0] address,
    inout  [15:0] data,
    input  inputReady,
    input  reset_n,
    input  clk,
    output reg [15:0] num_inst,
    output [15:0] output_port
    );

    localparam S_FETCH = 3'd0, S_DECODE = 3'd1, S_EXEC = 3'd2, S_MEM = 3'd3, S_WB = 3'd4;

    reg [2:0]  state;
    reg [15:0] PC;
    reg [15:0] instr;
    reg [15:0] dataReg;
    reg [15:0] wr_data_out;
    reg        mem_write;
    reg        open_port_r;

    wire [3:0] opcode = instr[15:12];
    wire [1:0] rs = instr[11:10];
    wire [1:0] rt = instr[9:8];
    wire [1:0] rd = instr[7:6];
    wire [5:0] func = instr[5:0];
    wire [7:0] imm8 = instr[7:0];
    wire [15:0] imm_ext = {{8{imm8[7]}}, imm8};

    wire RegDst, Jump, Branch, MemRead, MemtoReg, ALUSrc, RegWrite, OpenPort, MemWrite;
    wire [3:0] ALUOp;
    Control ctrl(.opcode(opcode), .func(func), .RegDst(RegDst), .Jump(Jump), .Branch(Branch),
                 .MemRead(MemRead), .MemtoReg(MemtoReg), .ALUOp(ALUOp), .MemWrite(MemWrite),
                 .ALUSrc(ALUSrc), .RegWrite(RegWrite), .OpenPort(OpenPort));

    wire [15:0] rf_d1, rf_d2, alu_c, alu_b;
    wire        bcond;
    wire [1:0]  wr_addr = (opcode==`OPCODE_JAL) ? 2'd3 : (RegDst ? rd : rt);
    wire [15:0] wr_val  = (opcode==`OPCODE_JAL || (opcode==`OPCODE_R && func==`FUNC_JRL)) ? (PC + 16'd1) :
                          (MemtoReg ? dataReg : alu_c);
    wire        rf_write = (state==S_WB) && RegWrite;

    RF rf(.write(rf_write), .clk(clk), .reset_n(reset_n), .addr1(rs), .addr2(rt), .addr3(wr_addr),
          .data1(rf_d1), .data2(rf_d2), .data3(wr_val));

    assign alu_b = ALUSrc ? imm_ext : rf_d2;
    ALU alu(.A(rf_d1), .B(alu_b), .OP(ALUOp), .C(alu_c), .bcond(bcond));

    wire is_jr = (opcode==`OPCODE_R) && (func==`FUNC_JPR || func==`FUNC_JRL);
    wire [15:0] pc_branch = PC + imm_ext;
    wire [15:0] nextPC = Jump ? {PC[15:12], instr[11:0]} :
                         is_jr ? rf_d1 :
                         (Branch && bcond) ? pc_branch : PC + 16'd1;

    assign data = (state==S_MEM && MemWrite) ? rf_d2 : 16'bz;
    assign output_port = (state==S_EXEC && open_port_r) ? rf_d1 : 16'bz;

    always @(*) begin
        readM = (state==S_FETCH) || (state==S_MEM && MemRead);
        address = (state==S_FETCH) ? PC : (state==S_MEM ? alu_c : PC);
    end

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state <= S_FETCH;
            PC <= 16'd0;
            num_inst <= 16'd0;
            instr <= 16'd0;
            dataReg <= 16'd0;
            open_port_r <= 1'b0;
        end else begin
            case (state)
                S_FETCH: if (inputReady) begin
                    instr <= data;
                    state <= S_DECODE;
                end
                S_DECODE: begin
                    open_port_r <= OpenPort;
                    state <= S_EXEC;
                end
                S_EXEC: begin
                    state <= (MemRead || MemWrite) ? S_MEM : S_WB;
                end
                S_MEM: if (inputReady) begin
                    if (MemRead) dataReg <= data;
                    state <= S_WB;
                end
                S_WB: begin
                    PC <= nextPC;
                    num_inst <= num_inst + 16'd1;
                    state <= S_FETCH;
                end
                default: state <= S_FETCH;
            endcase
        end
    end
endmodule
