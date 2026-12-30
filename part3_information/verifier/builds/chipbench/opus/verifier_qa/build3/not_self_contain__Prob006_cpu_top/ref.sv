// Reference: multi-cycle 16-bit CPU built around the provided Control, RF and
// ALU modules (the submission must define them, as the prompt instructs).
//
// Per instruction (no memory access):
//   FETCH : readM=1, address=PC, until the rising edge that samples inputReady=1,
//           which captures the instruction from data into IR.
//   EXEC  : readM=0, address=PC (output_port driven for WWD); the edge ending
//           this cycle writes the RF, updates PC and num_inst, and returns to FETCH.
// While reset_n is low: PC=0, num_inst=0, readM=0 (readM is 1 again as soon as
// reset_n is high).  LWD/SWD/HLT are modelled for completeness but not graded.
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

    reg  [2:0]  state;
    reg  [15:0] PC, IR, num, dataReg;

    wire [3:0] opcode = IR[15:12];
    wire [5:0] func   = IR[5:0];

    wire RegDst, Jump, Branch, MemRead, MemtoReg, MemWrite, ALUSrc, RegWrite, OpenPort;
    wire [3:0] ALUOp;

    Control u_ctrl (
        .opcode(opcode), .func(func),
        .RegDst(RegDst), .Jump(Jump), .Branch(Branch), .MemRead(MemRead),
        .MemtoReg(MemtoReg), .ALUOp(ALUOp), .MemWrite(MemWrite), .ALUSrc(ALUSrc),
        .RegWrite(RegWrite), .OpenPort(OpenPort)
    );

    wire is_r   = (opcode == 4'd15);
    wire is_jpr = is_r && (func == 6'd25);
    wire is_jrl = is_r && (func == 6'd26);
    wire is_hlt = is_r && (func == 6'd29);
    wire is_jal = (opcode == 4'd10);
    wire is_lwd = (opcode == 4'd7);
    wire is_swd = (opcode == 4'd8);

    wire [15:0] rd1, rd2, alu_c;
    wire        bcond;
    wire [15:0] imm16 = {{8{IR[7]}}, IR[7:0]};

    ALU u_alu (
        .A(rd1), .B(ALUSrc ? imm16 : rd2), .OP(ALUOp), .C(alu_c), .bcond(bcond)
    );

    wire [1:0]  waddr   = is_jal ? 2'd3 : (RegDst ? IR[7:6] : IR[9:8]);
    wire [15:0] wdata   = (state == S_WB) ? dataReg :
                          (is_jal || is_jrl) ? (PC + 16'd1) : alu_c;
    wire        exec_wr = RegWrite && !MemRead && (!is_r || func < 6'd8 || is_jrl);
    wire        rf_write = ((state == S_EXEC) && exec_wr) || (state == S_WB);

    RF u_rf (
        .write(rf_write), .clk(clk), .reset_n(reset_n),
        .addr1(IR[11:10]), .addr2(IR[9:8]), .addr3(waddr),
        .data1(rd1), .data2(rd2), .data3(wdata)
    );

    wire [15:0] nextPC = Jump ? {PC[15:12], IR[11:0]} :
                         (is_jpr || is_jrl) ? rd1 :
                         (Branch && bcond) ? (PC + imm16) :
                         (PC + 16'd1);

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state   <= S_FETCH;
            PC      <= 16'd0;
            IR      <= 16'd0;
            num     <= 16'd0;
            dataReg <= 16'd0;
        end else begin
            case (state)
                S_FETCH: if (inputReady) begin
                    IR    <= data;
                    state <= S_EXEC;
                end
                S_EXEC: begin
                    if (is_lwd || is_swd) begin
                        state <= S_MEM;
                    end else if (is_hlt) begin
                        num   <= num + 16'd1;
                        state <= S_HALT;
                    end else begin
                        PC    <= nextPC;
                        num   <= num + 16'd1;
                        state <= S_FETCH;
                    end
                end
                S_MEM: begin
                    if (is_lwd) begin
                        if (inputReady) begin
                            dataReg <= data;
                            state   <= S_WB;
                        end
                    end else begin
                        PC    <= nextPC;
                        num   <= num + 16'd1;
                        state <= S_FETCH;
                    end
                end
                S_WB: begin
                    PC    <= nextPC;
                    num   <= num + 16'd1;
                    state <= S_FETCH;
                end
                default: ;   // S_HALT: stay until reset
            endcase
        end
    end

    assign readM       = reset_n && ((state == S_FETCH) || (state == S_MEM && is_lwd));
    assign address     = (state == S_MEM) ? alu_c : PC;
    assign num_inst    = num;
    assign output_port = ((state == S_EXEC) && OpenPort) ? rd1 : 16'bz;
    assign data        = ((state == S_MEM) && is_swd) ? rd2 : 16'bz;
endmodule
