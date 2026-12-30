`default_nettype wire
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
    localparam [2:0] S_FETCH = 3'd0, S_EXEC = 3'd1, S_MEM = 3'd2, S_WB = 3'd3, S_HALT = 3'd4;

    reg [2:0]  state;
    reg [15:0] pc, instr, ninst, dataReg;
    reg [15:0] regs [0:3];

    wire [3:0]  opcode = instr[15:12];
    wire [5:0]  func   = instr[5:0];
    wire [1:0]  rs = instr[11:10], rt = instr[9:8], rd = instr[7:6];
    wire [15:0] imm_ext = {{8{instr[7]}}, instr[7:0]};
    wire        is_r = (opcode == 4'd15);

    // ---- presence of the provided modules (the submission must contain them) ----
    wire        p_regdst, p_jump, p_branch, p_memread, p_memtoreg, p_memwrite, p_alusrc, p_regwrite, p_openport;
    wire [3:0]  p_aluop;
    wire [15:0] p_d1, p_d2, p_c;
    wire        p_bcond;
    Control ref_ctrl_presence (.opcode(opcode), .func(func), .RegDst(p_regdst), .Jump(p_jump), .Branch(p_branch),
                               .MemRead(p_memread), .MemtoReg(p_memtoreg), .ALUOp(p_aluop), .MemWrite(p_memwrite),
                               .ALUSrc(p_alusrc), .RegWrite(p_regwrite), .OpenPort(p_openport));
    RF ref_rf_presence (.write(1'b0), .clk(clk), .reset_n(reset_n), .addr1(rs), .addr2(rt), .addr3(rd),
                        .data1(p_d1), .data2(p_d2), .data3(16'd0));
    ALU ref_alu_presence (.A(16'd0), .B(16'd0), .OP(4'd0), .C(p_c), .bcond(p_bcond));

    // ---- control (same equations as the provided Control module) ----
    wire c_regdst   = is_r;
    wire c_jump     = (opcode == 4'd9) || (opcode == 4'd10);
    wire c_branch   = (opcode <= 4'd3);
    wire c_alusrc   = !(is_r || opcode == 4'd1 || opcode == 4'd0);
    wire c_regwrite = !(opcode == 4'd8 || opcode <= 4'd3 || opcode == 4'd9 || func == 6'd28);
    wire c_openport = is_r && (func == 6'd28);
    reg  [3:0] c_aluop;
    always @(*) begin
        if (is_r && func < 6'd8)                              c_aluop = func[3:0];
        else if (opcode == 4'd4 || opcode == 4'd7 || opcode == 4'd8) c_aluop = 4'd0;
        else if (opcode == 4'd5)                              c_aluop = 4'd3;
        else if (opcode == 4'd6)                              c_aluop = 4'd8;
        else if (opcode == 4'd0)                              c_aluop = 4'd9;
        else if (opcode == 4'd1)                              c_aluop = 4'd10;
        else if (opcode == 4'd2)                              c_aluop = 4'd11;
        else if (opcode == 4'd3)                              c_aluop = 4'd12;
        else                                                  c_aluop = 4'd15;
    end

    // ---- register file read + ALU (same function as the provided ALU) ----
    wire [15:0] rd1 = regs[rs];
    wire [15:0] rd2 = regs[rt];
    wire [15:0] alu_b = c_alusrc ? imm_ext : rd2;
    reg  [15:0] alu_c;
    always @(*) begin
        case (c_aluop)
            4'd0:  alu_c = rd1 + alu_b;
            4'd1:  alu_c = rd1 - alu_b;
            4'd2:  alu_c = rd1 & alu_b;
            4'd3:  alu_c = rd1 | alu_b;
            4'd4:  alu_c = ~rd1;
            4'd5:  alu_c = ~rd1 + 16'd1;
            4'd6:  alu_c = rd1 << 1;
            4'd7:  alu_c = {rd1[15], rd1[15:1]};
            4'd8:  alu_c = {alu_b[7:0], 8'b0};
            4'd9:  alu_c = rd1 - alu_b;
            4'd10: alu_c = rd1 - alu_b;
            4'd11: alu_c = rd1;
            4'd12: alu_c = rd1;
            default: alu_c = 16'bz;
        endcase
    end
    wire bcond = (c_aluop == 4'd9)  ? (alu_c != 16'd0) :
                 (c_aluop == 4'd10) ? (alu_c == 16'd0) :
                 (c_aluop == 4'd11) ? ($signed(alu_c) > 0) :
                 (c_aluop == 4'd12) ? ($signed(alu_c) < 0) : 1'b0;

    wire is_lwd = (opcode == 4'd7);
    wire is_swd = (opcode == 4'd8);
    wire is_jal = (opcode == 4'd10);
    wire is_hlt = is_r && (func == 6'd29);
    wire is_jpr = is_r && (func == 6'd25);
    wire is_jrl = is_r && (func == 6'd26);
    wire is_rsys = is_r && (func >= 6'd25) && !is_jrl;   // JPR, RWD, WWD, HLT, ENI, DSI: no RF write

    wire [15:0] next_pc = (is_jpr || is_jrl) ? rd1 :
                          c_jump ? {pc[15:12], instr[11:0]} :
                          (c_branch && bcond) ? (pc + imm_ext) : (pc + 16'd1);
    wire [1:0]  waddr = is_jal ? 2'd3 : (c_regdst ? rd : rt);
    wire [15:0] wdata = (is_jal || is_jrl) ? (pc + 16'd1) : alu_c;
    wire        wr_exec = c_regwrite && !is_lwd && !is_swd && !is_rsys;

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state   <= S_FETCH;
            pc      <= 16'd0;
            instr   <= 16'd0;
            ninst   <= 16'd0;
            dataReg <= 16'd0;
            regs[0] <= 16'd0; regs[1] <= 16'd0; regs[2] <= 16'd0; regs[3] <= 16'd0;
        end else begin
            case (state)
                S_FETCH: begin
                    if (inputReady) begin
                        instr <= data;
                        state <= S_EXEC;
                    end
                end
                S_EXEC: begin
                    if (is_lwd || is_swd) begin
                        state <= S_MEM;
                    end else begin
                        if (wr_exec) regs[waddr] <= wdata;
                        ninst <= ninst + 16'd1;
                        if (is_hlt) state <= S_HALT;
                        else begin
                            pc    <= next_pc;
                            state <= S_FETCH;
                        end
                    end
                end
                S_MEM: begin
                    if (is_lwd) begin
                        if (inputReady) begin
                            dataReg <= data;
                            state   <= S_WB;
                        end
                    end else begin
                        pc    <= next_pc;
                        ninst <= ninst + 16'd1;
                        state <= S_FETCH;
                    end
                end
                S_WB: begin
                    regs[rt] <= dataReg;
                    pc    <= next_pc;
                    ninst <= ninst + 16'd1;
                    state <= S_FETCH;
                end
                default: ;   // halted until reset
            endcase
        end
    end

    assign readM       = reset_n & ((state == S_FETCH) | ((state == S_MEM) & is_lwd));
    assign address     = (state == S_MEM) ? alu_c : pc;
    assign data        = ((state == S_MEM) && is_swd) ? rd2 : 16'bz;
    assign num_inst    = ninst;
    assign output_port = ((state == S_EXEC) && c_openport) ? rd1 : 16'bz;
endmodule
