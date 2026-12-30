`define REF_FUNC_ADD 6'd0
`define REF_FUNC_SUB 6'd1
`define REF_FUNC_AND 6'd2
`define REF_FUNC_ORR 6'd3
`define REF_FUNC_NOT 6'd4
`define REF_FUNC_TCP 6'd5
`define REF_FUNC_SHL 6'd6
`define REF_FUNC_SHR 6'd7
`define REF_FUNC_RWD 6'd27
`define REF_FUNC_WWD 6'd28
`define REF_FUNC_JPR 6'd25
`define REF_FUNC_JRL 6'd26
`define REF_FUNC_HLT 6'd29
`define REF_FUNC_ENI 6'd30
`define REF_FUNC_DSI 6'd31

`define REF_OPCODE_ADI 4'd4
`define REF_OPCODE_ORI 4'd5
`define REF_OPCODE_LHI 4'd6
`define REF_OPCODE_LWD 4'd7
`define REF_OPCODE_SWD 4'd8
`define REF_OPCODE_BNE 4'd0
`define REF_OPCODE_BEQ 4'd1
`define REF_OPCODE_BGZ 4'd2
`define REF_OPCODE_BLZ 4'd3
`define REF_OPCODE_JMP 4'd9
`define REF_OPCODE_JAL 4'd10
`define REF_OPCODE_R   4'd15

module Ref_Control(
    input [3:0] opcode,
    input [5:0] func,
    output RegDst,
    output Jump,
    output Branch,
    output MemRead,
    output MemtoReg,
    output reg [3:0] Ref_ALUOp,
    output MemWrite,
    output Ref_ALUSrc,
    output RegWrite,
    output OpenPort
    );
    
    /* 
    Receives opcode and function code of an instruction, and generates control signals.
    RegDst  : Chooses Ref_RF write address (rt or rd)
    Jump    : Whether this instruction is a jump
    Branch  : Whether this instruction is a branch
    MemRead : Whether we should read data memory
    MemtoReg: Chooses what to write to Ref_RF (Ref_ALU result or data read from memory)
    Ref_ALUOp   : Ref_Controls Ref_ALU operation. Directly connected to the input OP of the Ref_ALU. (There is no Ref_ALU control module in this CPU)
    MemWrite: Whether we should write data to memory
    Ref_ALUSrc  : Chooses Ref_ALU second input (Second Ref_RF read data or sign-extended immediate)
    RegWrite: Whether we should write data to Ref_RF
    OpenPort: Wheter to open output_port of CPU
    */
    
    assign RegDst = (opcode==`REF_OPCODE_R);
    assign Jump = (opcode==`REF_OPCODE_JMP || opcode==`REF_OPCODE_JAL);
    assign Branch = (opcode==`REF_OPCODE_BEQ || opcode==`REF_OPCODE_BNE || opcode==`REF_OPCODE_BGZ || opcode==`REF_OPCODE_BLZ);
    assign MemRead = (opcode==`REF_OPCODE_LWD || opcode==`REF_OPCODE_SWD);
    assign MemtoReg = (opcode==`REF_OPCODE_LWD);
    assign MemWrite = (opcode==`REF_OPCODE_SWD);
    assign Ref_ALUSrc = !(opcode==`REF_OPCODE_R || opcode==`REF_OPCODE_BEQ || opcode==`REF_OPCODE_BNE);
    assign RegWrite = !(opcode==`REF_OPCODE_SWD || opcode==`REF_OPCODE_BEQ || opcode==`REF_OPCODE_BNE || opcode==`REF_OPCODE_BGZ || opcode==`REF_OPCODE_BLZ || opcode==`REF_OPCODE_JMP || func==`REF_FUNC_WWD);
    assign OpenPort = (opcode==`REF_OPCODE_R & func==`REF_FUNC_WWD);
    
    always @(*) begin
        if (opcode==`REF_OPCODE_R & func<8) Ref_ALUOp = func[3:0];
        else if (opcode==`REF_OPCODE_ADI || opcode==`REF_OPCODE_LWD || opcode==`REF_OPCODE_SWD) Ref_ALUOp = 0;
        else if (opcode==`REF_OPCODE_ORI) Ref_ALUOp = 3;
        else if (opcode==`REF_OPCODE_LHI) Ref_ALUOp = 8;
        else if (opcode==`REF_OPCODE_BNE) Ref_ALUOp = 9;
        else if (opcode==`REF_OPCODE_BEQ) Ref_ALUOp = 10;
        else if (opcode==`REF_OPCODE_BGZ) Ref_ALUOp = 11;
        else if (opcode==`REF_OPCODE_BLZ) Ref_ALUOp = 12;
        else Ref_ALUOp = 15;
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
    /*
    register[63:48] == register[16*3+: 16] (addr is 2'b11)
    register[47:32] == register[16*2+: 16] (addr is 2'b10)
    register[31:16] == register[16*1+: 16] (addr is 2'b01)
    register[15: 0] == register[16*0+: 16] (addr is 2'b00)
    */
    
    always @(posedge clk, negedge reset_n) begin
        // Asynchronous active low reset -> This used to be Synchronous reset; modified to asynchronous for Project 4.
    	if (!reset_n) register <= 64'b0;
    	// Synchronous data write
    	else if (write) register[16*addr3+: 16] <= data3;
    end
    
    // Asynchronous data read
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
            0:  C = A + B;          // ADD, ADI, LWD, SWD
            1:  C = A - B;          // SUB
            2:  C = A & B;          // AND
            3:  C = A | B;          // ORR, ORI
            4:  C = ~A;             // NOT
            5:  C = ~A + 1'b1;      // TCP
            6:  C = A << 1;         // SHL
            7:  C = A >>> 1;        // SHR
            8:  C = {B[7:0], 8'b0}; // LHI
            9:  C = A - B;          // BNE
            10: C = A - B;          // BEQ
            11: C = A;              // BGZ
            12: C = A;              // BLZ
            default: C = 16'bz;
        endcase
    end
    
    // Using assign, C and bcond change at the same time.
    // The timing would have been different if they were inside a single always block. 
    assign bcond = OP==9  ? (C!=0) :        // BNE
                   OP==10 ? (C==0) :        // BEQ
                   OP==11 ? (C>0)  :        // BGZ                
                   OP==12 ? (C<0)  : 0;     // BLZ
    
endmodule

module RefModule(output readM, output [15:0] address, inout [15:0] data, input inputReady,
  input reset_n, input clk, output reg [15:0] num_inst, output [15:0] output_port);
  localparam S_FETCH=2'd0, S_EXEC=2'd1, S_MEM=2'd2, S_HALT=2'd3;
  reg [1:0] state;
  reg [15:0] PC, IR;
  wire [3:0] opcode = IR[15:12];
  wire [5:0] func = IR[5:0];
  wire RegDst, Jump, Branch, MemRead, MemtoReg, MemWrite, Ref_ALUSrc, RegWrite, OpenPort;
  wire [3:0] Ref_ALUOp;
  Ref_Control ctrl(.opcode(opcode), .func(func), .RegDst(RegDst), .Jump(Jump), .Branch(Branch),
    .MemRead(MemRead), .MemtoReg(MemtoReg), .Ref_ALUOp(Ref_ALUOp), .MemWrite(MemWrite), .Ref_ALUSrc(Ref_ALUSrc),
    .RegWrite(RegWrite), .OpenPort(OpenPort));
  wire isR = (opcode == `REF_OPCODE_R);
  wire isJAL = (opcode == `REF_OPCODE_JAL);
  wire isJRL = isR && (func == `REF_FUNC_JRL);
  wire isJPR = isR && (func == `REF_FUNC_JPR);
  wire isHLT = isR && (func == `REF_FUNC_HLT);
  wire isLWD = (opcode == `REF_OPCODE_LWD);
  wire isSWD = (opcode == `REF_OPCODE_SWD);
  wire memop = isLWD || isSWD;
  wire wen = isJAL || isLWD || (opcode==`REF_OPCODE_ADI) || (opcode==`REF_OPCODE_ORI) || (opcode==`REF_OPCODE_LHI)
             || (isR && (func <= 6'd7 || func == `REF_FUNC_JRL));
  wire [1:0] waddr = isJAL ? 2'd3 : (RegDst ? IR[7:6] : IR[9:8]);
  wire [15:0] pc1 = PC + 16'd1;
  wire [15:0] rd1, rd2, alu_c;
  wire bcond;
  wire [15:0] simm = {{8{IR[7]}}, IR[7:0]};
  wire [15:0] aluB = Ref_ALUSrc ? simm : rd2;
  wire in_exec = (state == S_EXEC) && !isHLT;
  wire in_mem = (state == S_MEM);
  wire finish = (in_exec && !memop) || (in_mem && inputReady);
  wire [15:0] wdata = (isJAL || isJRL) ? pc1 : (MemtoReg ? data : alu_c);
  Ref_RF rf(.write(finish && wen), .clk(clk), .reset_n(reset_n), .addr1(IR[11:10]), .addr2(IR[9:8]),
    .addr3(waddr), .data1(rd1), .data2(rd2), .data3(wdata));
  Ref_ALU alu(.A(rd1), .B(aluB), .OP(Ref_ALUOp), .C(alu_c), .bcond(bcond));
  wire [15:0] nextPC = Jump ? {PC[15:12], IR[11:0]} :
                       (isJPR || isJRL) ? rd1 :
                       (Branch && bcond) ? (PC + simm) : pc1;
  assign readM = reset_n && ((state == S_FETCH) || (in_mem && isLWD));
  assign address = in_mem ? alu_c : PC;
  assign data = (in_mem && isSWD) ? rd2 : 16'bz;
  assign output_port = (state == S_EXEC && OpenPort) ? rd1 : 16'bz;
  always @(posedge clk or negedge reset_n) begin
    if (!reset_n) begin
      state <= S_FETCH; PC <= 16'd0; IR <= 16'd0; num_inst <= 16'd0;
    end else begin
      case (state)
        S_FETCH: if (inputReady) begin IR <= data; state <= S_EXEC; end
        S_EXEC: begin
          if (isHLT) state <= S_HALT;
          else if (memop) state <= S_MEM;
          else begin PC <= nextPC; num_inst <= num_inst + 1'b1; state <= S_FETCH; end
        end
        S_MEM: if (inputReady) begin PC <= nextPC; num_inst <= num_inst + 1'b1; state <= S_FETCH; end
        default: ;
      endcase
    end
  end
endmodule
