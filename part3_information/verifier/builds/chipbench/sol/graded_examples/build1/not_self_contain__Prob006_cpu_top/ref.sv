`define Ref_FUNC_ADD 6'd0
`define Ref_FUNC_SUB 6'd1
`define Ref_FUNC_AND 6'd2
`define Ref_FUNC_ORR 6'd3
`define Ref_FUNC_NOT 6'd4
`define Ref_FUNC_TCP 6'd5
`define Ref_FUNC_SHL 6'd6
`define Ref_FUNC_SHR 6'd7
`define Ref_FUNC_RWD 6'd27
`define Ref_FUNC_WWD 6'd28
`define Ref_FUNC_JPR 6'd25
`define Ref_FUNC_JRL 6'd26
`define Ref_FUNC_HLT 6'd29
`define Ref_FUNC_ENI 6'd30
`define Ref_FUNC_DSI 6'd31

`define Ref_OPCODE_ADI 4'd4
`define Ref_OPCODE_ORI 4'd5
`define Ref_OPCODE_LHI 4'd6
`define Ref_OPCODE_LWD 4'd7
`define Ref_OPCODE_SWD 4'd8
`define Ref_OPCODE_BNE 4'd0
`define Ref_OPCODE_BEQ 4'd1
`define Ref_OPCODE_BGZ 4'd2
`define Ref_OPCODE_BLZ 4'd3
`define Ref_OPCODE_JMP 4'd9
`define Ref_OPCODE_JAL 4'd10
`define Ref_OPCODE_R   4'd15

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
    
    assign RegDst = (opcode==`Ref_OPCODE_R);
    assign Jump = (opcode==`Ref_OPCODE_JMP || opcode==`Ref_OPCODE_JAL);
    assign Branch = (opcode==`Ref_OPCODE_BEQ || opcode==`Ref_OPCODE_BNE || opcode==`Ref_OPCODE_BGZ || opcode==`Ref_OPCODE_BLZ);
    assign MemRead = (opcode==`Ref_OPCODE_LWD || opcode==`Ref_OPCODE_SWD);
    assign MemtoReg = (opcode==`Ref_OPCODE_LWD);
    assign MemWrite = (opcode==`Ref_OPCODE_SWD);
    assign ALUSrc = !(opcode==`Ref_OPCODE_R || opcode==`Ref_OPCODE_BEQ || opcode==`Ref_OPCODE_BNE);
    assign RegWrite = !(opcode==`Ref_OPCODE_SWD || opcode==`Ref_OPCODE_BEQ || opcode==`Ref_OPCODE_BNE || opcode==`Ref_OPCODE_BGZ || opcode==`Ref_OPCODE_BLZ || opcode==`Ref_OPCODE_JMP || func==`Ref_FUNC_WWD);
    assign OpenPort = (opcode==`Ref_OPCODE_R & func==`Ref_FUNC_WWD);
    
    always @(*) begin
        if (opcode==`Ref_OPCODE_R & func<8) ALUOp = func[3:0];
        else if (opcode==`Ref_OPCODE_ADI || opcode==`Ref_OPCODE_LWD || opcode==`Ref_OPCODE_SWD) ALUOp = 0;
        else if (opcode==`Ref_OPCODE_ORI) ALUOp = 3;
        else if (opcode==`Ref_OPCODE_LHI) ALUOp = 8;
        else if (opcode==`Ref_OPCODE_BNE) ALUOp = 9;
        else if (opcode==`Ref_OPCODE_BEQ) ALUOp = 10;
        else if (opcode==`Ref_OPCODE_BGZ) ALUOp = 11;
        else if (opcode==`Ref_OPCODE_BLZ) ALUOp = 12;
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
    output readM,
    output [15:0] address,
    inout  [15:0] data,
    input  inputReady,
    input  reset_n,
    input  clk,
    output reg [15:0] num_inst,
    output [15:0] output_port
);
    localparam [2:0] S_FETCH = 3'd0, S_EXEC = 3'd1, S_MEM = 3'd2, S_WB = 3'd3, S_HALT = 3'd4;

    reg [2:0]  state;
    reg [15:0] PC;
    reg [15:0] IR;
    reg [15:0] dataReg;

    // instruction fields
    wire [3:0]  opcode = IR[15:12];
    wire [5:0]  func   = IR[5:0];
    wire [1:0]  rs     = IR[11:10];
    wire [1:0]  rt     = IR[9:8];
    wire [1:0]  rd     = IR[7:6];
    wire [15:0] imm_se = {{8{IR[7]}}, IR[7:0]};

    // control signals
    wire       RegDst, Jump, Branch, MemRead, MemtoReg, MemWrite, ALUSrc, RegWrite, OpenPort;
    wire [3:0] ALUOp;
    Ref_Control u_ctrl(
        .opcode(opcode), .func(func),
        .RegDst(RegDst), .Jump(Jump), .Branch(Branch), .MemRead(MemRead),
        .MemtoReg(MemtoReg), .ALUOp(ALUOp), .MemWrite(MemWrite),
        .ALUSrc(ALUSrc), .RegWrite(RegWrite), .OpenPort(OpenPort)
    );

    // datapath wires
    wire [15:0] rd1, rd2, alu_c, wb_data, alu_b;
    wire        bcond, rf_we;
    wire [1:0]  wb_addr;

    assign alu_b = ALUSrc ? imm_se : rd2;

    Ref_RF u_rf(
        .write(rf_we), .clk(clk), .reset_n(reset_n),
        .addr1(rs), .addr2(rt), .addr3(wb_addr),
        .data1(rd1), .data2(rd2), .data3(wb_data)
    );

    Ref_ALU u_alu(.A(rd1), .B(alu_b), .OP(ALUOp), .C(alu_c), .bcond(bcond));

    // instruction classes
    wire isR        = (opcode == `Ref_OPCODE_R);
    wire is_jpr     = isR & (func == `Ref_FUNC_JPR);
    wire is_jrl     = isR & (func == `Ref_FUNC_JRL);
    wire is_rwd     = isR & (func == `Ref_FUNC_RWD);
    wire is_hlt     = isR & (func == `Ref_FUNC_HLT);
    wire is_lwd     = (opcode == `Ref_OPCODE_LWD);
    wire is_swd     = (opcode == `Ref_OPCODE_SWD);
    wire is_jal     = (opcode == `Ref_OPCODE_JAL);
    wire is_mem     = is_lwd | is_swd;
    wire is_read_mem = is_lwd | is_rwd;

    // next PC
    wire [15:0] pc_plus1 = PC + 16'd1;
    wire [15:0] br_tgt   = PC + imm_se;
    wire [15:0] next_pc  = Jump ? {PC[15:12], IR[11:0]} :
                           (is_jpr | is_jrl) ? rd1 :
                           (Branch & bcond) ? br_tgt : pc_plus1;

    // register write-back (own decode: Ref_Control's RegWrite is not used for JAL/JPR/HLT etc.)
    wire wb_en = (isR & ((func <= 6'd7) | is_jrl | is_rwd)) |
                 (opcode == `Ref_OPCODE_ADI) | (opcode == `Ref_OPCODE_ORI) |
                 (opcode == `Ref_OPCODE_LHI) | is_lwd | is_jal;
    wire exec_direct = (state == S_EXEC) & ~is_mem & ~is_rwd;

    assign rf_we   = wb_en & ((state == S_WB) | exec_direct);
    assign wb_addr = is_jal ? 2'd3 : (RegDst ? rd : rt);
    assign wb_data = (is_lwd | is_rwd) ? dataReg :
                     (is_jal | is_jrl) ? pc_plus1 : alu_c;

    // bus / outputs
    assign readM      = reset_n & ((state == S_FETCH) | ((state == S_MEM) & is_read_mem));
    assign address    = ((state == S_MEM) & is_mem) ? alu_c : PC;
    assign data       = ((state == S_MEM) & is_swd) ? rd2 : 16'bz;
    assign output_port = ((state == S_EXEC) & OpenPort) ? rd1 : 16'bz;

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state    <= S_FETCH;
            PC       <= 16'd0;
            num_inst <= 16'd0;
            IR       <= 16'd0;
            dataReg  <= 16'd0;
        end else begin
            case (state)
                S_FETCH: begin
                    if (inputReady) begin
                        IR    <= data;
                        state <= S_EXEC;
                    end
                end
                S_EXEC: begin
                    if (is_hlt) begin
                        state <= S_HALT;
                    end else if (is_mem | is_rwd) begin
                        state <= S_MEM;
                    end else begin
                        PC       <= next_pc;
                        num_inst <= num_inst + 16'd1;
                        state    <= S_FETCH;
                    end
                end
                S_MEM: begin
                    if (inputReady) begin
                        if (is_read_mem) begin
                            dataReg <= data;
                            state   <= S_WB;
                        end else begin
                            PC       <= next_pc;
                            num_inst <= num_inst + 16'd1;
                            state    <= S_FETCH;
                        end
                    end
                end
                S_WB: begin
                    PC       <= next_pc;
                    num_inst <= num_inst + 16'd1;
                    state    <= S_FETCH;
                end
                default: state <= S_HALT;
            endcase
        end
    end
endmodule
