// Reference model of the simplified 16-bit CPU (TopModule).
// The provided Control, RF and ALU modules are instantiated from the candidate's source (not defined here).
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
    localparam [2:0] S_FETCH = 3'd0,   // readM=1, address=PC, wait for inputReady
                     S_EXEC  = 3'd1,   // execute cycle: readM=0, address=PC
                     S_MEM   = 3'd2,   // LWD/SWD memory phase: address = rs+imm
                     S_WB    = 3'd3,   // LWD write-back cycle
                     S_HALT  = 3'd4;   // after HLT

    reg [2:0]  state;
    reg [15:0] pc;
    reg [15:0] ninst;
    reg [15:0] ir;
    reg [15:0] dataReg;

    wire [3:0] opcode = ir[15:12];
    wire [1:0] rs     = ir[11:10];
    wire [1:0] rt     = ir[9:8];
    wire [1:0] rd     = ir[7:6];
    wire [7:0] imm    = ir[7:0];
    wire [5:0] func   = ir[5:0];

    // ------------------------------------------------------------ provided submodules
    wire       c_RegDst, c_Jump, c_Branch, c_MemRead, c_MemtoReg, c_MemWrite, c_ALUSrc, c_RegWrite, c_OpenPort;
    wire [3:0] c_ALUOp;
    Control ctrl_i (.opcode(opcode), .func(func), .RegDst(c_RegDst), .Jump(c_Jump), .Branch(c_Branch),
                    .MemRead(c_MemRead), .MemtoReg(c_MemtoReg), .ALUOp(c_ALUOp), .MemWrite(c_MemWrite),
                    .ALUSrc(c_ALUSrc), .RegWrite(c_RegWrite), .OpenPort(c_OpenPort));

    wire [15:0] sext_imm = {{8{imm[7]}}, imm};
    wire [15:0] rf_d1, rf_d2;
    wire [15:0] alu_a = rf_d1;
    wire [15:0] alu_b = c_ALUSrc ? sext_imm : rf_d2;
    wire [15:0] alu_c;
    wire        alu_bcond;
    ALU alu_i (.A(alu_a), .B(alu_b), .OP(c_ALUOp), .C(alu_c), .bcond(alu_bcond));

    // instruction classes (beyond what the provided Control says)
    wire is_r    = (opcode == 4'd15);
    wire is_lwd  = (opcode == 4'd7);
    wire is_swd  = (opcode == 4'd8);
    wire is_jal  = (opcode == 4'd10);
    wire is_jpr  = is_r && (func == 6'd25);
    wire is_jrl  = is_r && (func == 6'd26);
    wire is_hlt  = is_r && (func == 6'd29);
    wire no_wb_r = is_r && (func == 6'd25 || func == 6'd27 || func == 6'd29 || func == 6'd30 || func == 6'd31);

    wire [15:0] pc_plus1 = pc + 16'd1;
    wire [15:0] next_pc  = (c_Jump)                  ? {pc[15:12], ir[11:0]} :
                           (is_jpr || is_jrl)        ? rf_d1 :
                           (c_Branch && alu_bcond)   ? (pc + sext_imm) :
                                                       pc_plus1;

    // register file write port
    wire        exec_wr = (state == S_EXEC) && !is_lwd && !is_swd && !no_wb_r && (c_RegWrite || is_jal || is_jrl);
    wire        rf_write = exec_wr || (state == S_WB);
    wire [1:0]  rf_waddr = (state == S_WB) ? rt :
                           is_jal          ? 2'd3 :
                           c_RegDst        ? rd : rt;
    wire [15:0] rf_wdata = (state == S_WB)       ? dataReg :
                           (is_jal || is_jrl)    ? pc_plus1 :
                                                   alu_c;
    RF rf_i (.write(rf_write), .clk(clk), .reset_n(reset_n), .addr1(rs), .addr2(rt), .addr3(rf_waddr),
             .data1(rf_d1), .data2(rf_d2), .data3(rf_wdata));

    // ------------------------------------------------------------ control FSM
    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state   <= S_FETCH;
            pc      <= 16'd0;
            ninst   <= 16'd0;
            ir      <= 16'd0;
            dataReg <= 16'd0;
        end else begin
            case (state)
                S_FETCH: begin
                    if (inputReady) begin
                        ir    <= data;
                        state <= S_EXEC;
                    end
                end
                S_EXEC: begin
                    if (is_lwd || is_swd) begin
                        state <= S_MEM;
                    end else if (is_hlt) begin
                        ninst <= ninst + 16'd1;
                        state <= S_HALT;
                    end else begin
                        pc    <= next_pc;
                        ninst <= ninst + 16'd1;
                        state <= S_FETCH;
                    end
                end
                S_MEM: begin
                    if (is_lwd) begin
                        if (inputReady) begin
                            dataReg <= data;
                            state   <= S_WB;
                        end
                    end else begin                    // SWD: one cycle with the data on the bus
                        pc    <= next_pc;
                        ninst <= ninst + 16'd1;
                        state <= S_FETCH;
                    end
                end
                S_WB: begin
                    pc    <= next_pc;
                    ninst <= ninst + 16'd1;
                    state <= S_FETCH;
                end
                default: ;                            // S_HALT: stay
            endcase
        end
    end

    // ------------------------------------------------------------ outputs
    assign readM       = reset_n && ((state == S_FETCH) || (state == S_MEM && is_lwd));
    assign address     = (state == S_MEM) ? alu_c : pc;
    assign data        = (state == S_MEM && is_swd) ? rf_d2 : 16'bz;
    assign num_inst    = ninst;
    assign output_port = (state == S_EXEC && c_OpenPort) ? rf_d1 : 16'bz;
endmodule
