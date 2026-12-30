// Reference: multi-cycle 16-bit CPU.  Instantiates the provided Control, RF and ALU modules
// (their definitions come from the submission).
//  FETCH : readM=1, address=PC; the clock edge that samples inputReady=1 captures the instruction.
//  EXEC  : readM=0, address=PC; output_port = RF[rs] for WWD (16'bz in every other cycle).
//          The next edge writes the register file, updates PC and num_inst and starts the next
//          fetch (LWD/SWD go to a memory phase instead; HLT counts and then stops fetching).
//  reset_n: asynchronous, active low; PC, num_inst and readM are 0 while it is low and the fetch
//          of address 0 starts as soon as it is high.
//  nextPC: Jump ? {PC[15:12], IR[11:0]} : (Branch & bcond) ? PC + sext(imm) : PC + 1.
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
    localparam S_IF = 3'd0, S_EX = 3'd1, S_MEM = 3'd2, S_WB = 3'd3, S_HLT = 3'd4;

    reg [2:0]  state;
    reg [15:0] PC, IR, dataReg, inst_cnt;

    wire [3:0] opcode = IR[15:12];
    wire [1:0] rs     = IR[11:10];
    wire [1:0] rt     = IR[9:8];
    wire [1:0] rd     = IR[7:6];
    wire [7:0] imm    = IR[7:0];
    wire [5:0] func   = IR[5:0];
    wire [15:0] simm  = {{8{imm[7]}}, imm};

    wire RegDst, Jump, Branch, MemRead, MemtoReg, MemWrite, ALUSrc, RegWrite, OpenPort;
    wire [3:0] ALUOp;
    Control u_ctrl (
        .opcode(opcode), .func(func), .RegDst(RegDst), .Jump(Jump), .Branch(Branch), .MemRead(MemRead),
        .MemtoReg(MemtoReg), .ALUOp(ALUOp), .MemWrite(MemWrite), .ALUSrc(ALUSrc), .RegWrite(RegWrite),
        .OpenPort(OpenPort)
    );

    wire is_r   = (opcode == 4'd15);
    wire is_lwd = (opcode == 4'd7);
    wire is_swd = (opcode == 4'd8);
    wire is_jal = (opcode == 4'd10);
    wire is_jpr = is_r && (func == 6'd25);
    wire is_jrl = is_r && (func == 6'd26);
    wire is_hlt = is_r && (func == 6'd29);
    wire no_wb  = is_r && (func == 6'd25 || func == 6'd27 || func == 6'd29 || func == 6'd30 || func == 6'd31);

    wire [15:0] rd1, rd2, aluC;
    wire        bcond;
    ALU u_alu (.A(rd1), .B(ALUSrc ? simm : rd2), .OP(ALUOp), .C(aluC), .bcond(bcond));

    reg        rf_we;
    reg [1:0]  rf_wa;
    reg [15:0] rf_wd;
    always @(*) begin
        rf_we = 1'b0;
        rf_wa = RegDst ? rd : rt;
        rf_wd = aluC;
        if (state == S_EX && !is_lwd && !is_swd) begin
            if (is_jal)      begin rf_we = 1'b1; rf_wa = 2'd3; rf_wd = PC + 16'd1; end
            else if (is_jrl) begin rf_we = 1'b1; rf_wa = rd;   rf_wd = PC + 16'd1; end
            else             rf_we = RegWrite && !no_wb;
        end else if (state == S_WB) begin
            rf_we = 1'b1; rf_wa = rt; rf_wd = dataReg;
        end
    end
    RF u_rf (
        .write(rf_we), .clk(clk), .reset_n(reset_n), .addr1(rs), .addr2(rt), .addr3(rf_wa),
        .data1(rd1), .data2(rd2), .data3(rf_wd)
    );

    wire [15:0] nextPC = (is_jpr || is_jrl) ? rd1 :
                         Jump               ? {PC[15:12], IR[11:0]} :
                         (Branch && bcond)  ? PC + simm : PC + 16'd1;

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state    <= S_IF;
            PC       <= 16'd0;
            inst_cnt <= 16'd0;
        end else begin
            case (state)
                S_IF: if (inputReady) begin IR <= data; state <= S_EX; end
                S_EX: begin
                    if (is_lwd || is_swd) state <= S_MEM;
                    else if (is_hlt) begin inst_cnt <= inst_cnt + 16'd1; state <= S_HLT; end
                    else begin
                        PC       <= nextPC;
                        inst_cnt <= inst_cnt + 16'd1;
                        state    <= S_IF;
                    end
                end
                S_MEM: begin
                    if (is_lwd) begin
                        if (inputReady) begin dataReg <= data; state <= S_WB; end
                    end else begin
                        PC <= PC + 16'd1; inst_cnt <= inst_cnt + 16'd1; state <= S_IF;
                    end
                end
                S_WB: begin
                    PC <= PC + 16'd1; inst_cnt <= inst_cnt + 16'd1; state <= S_IF;
                end
                default: ;   // S_HLT: stay until reset
            endcase
        end
    end

    assign readM       = reset_n && ((state == S_IF) || (state == S_MEM && is_lwd));
    assign address     = (state == S_MEM) ? aluC : PC;
    assign data        = (state == S_MEM && is_swd) ? rd2 : 16'bz;
    assign num_inst    = inst_cnt;
    assign output_port = (state == S_EX && OpenPort) ? rd1 : 16'bz;
endmodule
