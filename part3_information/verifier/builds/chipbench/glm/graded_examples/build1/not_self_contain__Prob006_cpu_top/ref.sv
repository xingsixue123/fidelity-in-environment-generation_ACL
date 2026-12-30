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
    Control u_ctrl(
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

    RF u_rf(
        .write(rf_we), .clk(clk), .reset_n(reset_n),
        .addr1(rs), .addr2(rt), .addr3(wb_addr),
        .data1(rd1), .data2(rd2), .data3(wb_data)
    );

    ALU u_alu(.A(rd1), .B(alu_b), .OP(ALUOp), .C(alu_c), .bcond(bcond));

    // instruction classes
    wire isR        = (opcode == `OPCODE_R);
    wire is_jpr     = isR & (func == `FUNC_JPR);
    wire is_jrl     = isR & (func == `FUNC_JRL);
    wire is_rwd     = isR & (func == `FUNC_RWD);
    wire is_hlt     = isR & (func == `FUNC_HLT);
    wire is_lwd     = (opcode == `OPCODE_LWD);
    wire is_swd     = (opcode == `OPCODE_SWD);
    wire is_jal     = (opcode == `OPCODE_JAL);
    wire is_mem     = is_lwd | is_swd;
    wire is_read_mem = is_lwd | is_rwd;

    // next PC
    wire [15:0] pc_plus1 = PC + 16'd1;
    wire [15:0] br_tgt   = PC + imm_se;
    wire [15:0] next_pc  = Jump ? {PC[15:12], IR[11:0]} :
                           (is_jpr | is_jrl) ? rd1 :
                           (Branch & bcond) ? br_tgt : pc_plus1;

    // register write-back (own decode: Control's RegWrite is not used for JAL/JPR/HLT etc.)
    wire wb_en = (isR & ((func <= 6'd7) | is_jrl | is_rwd)) |
                 (opcode == `OPCODE_ADI) | (opcode == `OPCODE_ORI) |
                 (opcode == `OPCODE_LHI) | is_lwd | is_jal;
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
