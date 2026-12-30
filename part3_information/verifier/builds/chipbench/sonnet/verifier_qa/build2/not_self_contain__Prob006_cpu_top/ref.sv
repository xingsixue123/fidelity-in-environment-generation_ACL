// Reference model for cpu_top.
// Instantiates the PROVIDED modules Control, RF and ALU (supplied by the candidate file; not defined here).
// No `define macros are used: literal constants only.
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
    // Phases.  FETCH: readM=1, address=PC, wait for inputReady.  EXEC: one cycle, readM=0, address=PC.
    // LMEM/LWB/SMEM/HALT are kept for completeness only (LWD/SWD/HLT are never exercised by the testbench).
    localparam [2:0] S_FETCH = 3'd0,
                     S_EXEC  = 3'd1,
                     S_LMEM  = 3'd2,   // LWD: readM=1, address=rs+imm, wait for inputReady
                     S_LWB   = 3'd3,   // LWD: one write-back cycle
                     S_SMEM  = 3'd4,   // SWD: one cycle, readM=0, address=rs+imm, rt on data
                     S_HALT  = 3'd5;   // HLT: stop fetching

    reg [2:0]  state;
    reg [15:0] pc;
    reg [15:0] ninst;
    reg [15:0] ir;
    reg [15:0] dreg;

    // ---------------- decode of the saved instruction ----------------
    wire [3:0]  opcode = ir[15:12];
    wire [1:0]  rs     = ir[11:10];
    wire [1:0]  rt     = ir[9:8];
    wire [1:0]  rd     = ir[7:6];
    wire [5:0]  func   = ir[5:0];
    wire [15:0] imm    = {{8{ir[7]}}, ir[7:0]};

    wire is_r   = (opcode == 4'd15);
    wire is_lwd = (opcode == 4'd7);
    wire is_swd = (opcode == 4'd8);
    wire is_jal = (opcode == 4'd10);
    wire is_jpr = is_r && (func == 6'd25);
    wire is_jrl = is_r && (func == 6'd26);
    wire is_hlt = is_r && (func == 6'd29);

    wire       RegDst, Jump, Branch, MemRead, MemtoReg, MemWrite, ALUSrc, RegWrite, OpenPort;
    wire [3:0] ALUOp;
    Control u_ctl (
        .opcode(opcode), .func(func),
        .RegDst(RegDst), .Jump(Jump), .Branch(Branch), .MemRead(MemRead), .MemtoReg(MemtoReg),
        .ALUOp(ALUOp), .MemWrite(MemWrite), .ALUSrc(ALUSrc), .RegWrite(RegWrite), .OpenPort(OpenPort)
    );

    // ---------------- register file and ALU ----------------
    wire [15:0] rd1, rd2, alu_c;
    wire        bcond;
    wire [15:0] alu_b = ALUSrc ? imm : rd2;

    wire        exec_wr = (state == S_EXEC) &&
                          ((RegWrite && !is_lwd && (!is_r || (func < 6'd8))) || is_jal || is_jrl);
    wire        rf_we   = exec_wr || (state == S_LWB);
    wire [1:0]  rf_wa   = (state == S_LWB) ? rt : is_jal ? 2'd3 : (RegDst ? rd : rt);
    wire [15:0] rf_wd   = (state == S_LWB) ? dreg : (is_jal || is_jrl) ? (pc + 16'd1) : alu_c;

    RF u_rf (
        .write(rf_we), .clk(clk), .reset_n(reset_n),
        .addr1(rs), .addr2(rt), .addr3(rf_wa),
        .data1(rd1), .data2(rd2), .data3(rf_wd)
    );

    ALU u_alu (.A(rd1), .B(alu_b), .OP(ALUOp), .C(alu_c), .bcond(bcond));

    // ---------------- next PC ----------------
    wire [15:0] next_pc = (is_jpr || is_jrl)  ? rd1 :
                          Jump                ? {pc[15:12], ir[11:0]} :
                          (Branch && bcond)   ? (pc + imm) :
                                                (pc + 16'd1);

    // ---------------- control FSM (asynchronous active-low reset) ----------------
    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state <= S_FETCH;
            pc    <= 16'd0;
            ninst <= 16'd0;
            ir    <= 16'd0;
            dreg  <= 16'd0;
        end else begin
            case (state)
                S_FETCH: begin
                    if (inputReady) begin
                        ir    <= data;
                        state <= S_EXEC;
                    end
                end
                S_EXEC: begin
                    if (is_lwd)      state <= S_LMEM;
                    else if (is_swd) state <= S_SMEM;
                    else begin
                        ninst <= ninst + 16'd1;
                        if (is_hlt) state <= S_HALT;
                        else begin
                            pc    <= next_pc;
                            state <= S_FETCH;
                        end
                    end
                end
                S_LMEM: begin
                    if (inputReady) begin
                        dreg  <= data;
                        state <= S_LWB;
                    end
                end
                S_LWB: begin
                    pc    <= pc + 16'd1;
                    ninst <= ninst + 16'd1;
                    state <= S_FETCH;
                end
                S_SMEM: begin
                    pc    <= pc + 16'd1;
                    ninst <= ninst + 16'd1;
                    state <= S_FETCH;
                end
                default: ;   // S_HALT: stay
            endcase
        end
    end

    // ---------------- outputs ----------------
    // readM: 0 while reset_n is low; the fetch starts as soon as reset_n is high.
    assign readM       = reset_n && ((state == S_FETCH) || (state == S_LMEM));
    assign address     = ((state == S_LMEM) || (state == S_SMEM)) ? alu_c : pc;
    assign num_inst    = ninst;
    // output_port is driven only in the execute cycle of a WWD, otherwise high impedance (also in reset)
    assign output_port = (reset_n && (state == S_EXEC) && OpenPort) ? rd1 : 16'bz;
    assign data        = (state == S_SMEM) ? rd2 : 16'bz;
endmodule
