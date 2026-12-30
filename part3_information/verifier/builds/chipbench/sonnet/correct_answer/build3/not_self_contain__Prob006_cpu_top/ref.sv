// Reference model of the 16-bit multi-cycle CPU.
// Private copies of the provided Control / RF / ALU modules (prefixed Ref_, macros expanded to literals so that no
// `define from the candidate file can clash).
//
// Cycle behaviour (all clocked on posedge clk, async active-low reset_n):
//   FETCH : readM=1, address=PC, wait (any number of cycles) until inputReady=1 at a clock edge; that edge captures
//           data into IR and moves to EXEC.
//   EXEC  : one cycle, readM=0, address=PC.  output_port = rs value only in this cycle of a WWD, else 16'bz.
//           Non-memory instruction: the next edge writes RF, updates PC and num_inst and starts the next FETCH.
//           LWD/SWD: the next edge moves to MEM.
//   MEM   : address = rs+imm.  LWD: readM=1; SWD: readM=0 and data bus driven with the rt value.  Waits for inputReady=1
//           at a clock edge; that edge writes RF (LWD), updates PC and num_inst and starts the next FETCH.
//   HLT   : stays halted (behaviour not covered by the tests).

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
    assign RegDst   = (opcode == 4'd15);
    assign Jump     = (opcode == 4'd9 || opcode == 4'd10);
    assign Branch   = (opcode == 4'd1 || opcode == 4'd0 || opcode == 4'd2 || opcode == 4'd3);
    assign MemRead  = (opcode == 4'd7 || opcode == 4'd8);
    assign MemtoReg = (opcode == 4'd7);
    assign MemWrite = (opcode == 4'd8);
    assign ALUSrc   = !(opcode == 4'd15 || opcode == 4'd1 || opcode == 4'd0);
    assign RegWrite = !(opcode == 4'd8 || opcode == 4'd1 || opcode == 4'd0 || opcode == 4'd2 || opcode == 4'd3 || opcode == 4'd9 || func == 6'd28);
    assign OpenPort = (opcode == 4'd15 & func == 6'd28);

    always @(*) begin
        if (opcode == 4'd15 & func < 8) ALUOp = func[3:0];
        else if (opcode == 4'd4 || opcode == 4'd7 || opcode == 4'd8) ALUOp = 0;
        else if (opcode == 4'd5) ALUOp = 3;
        else if (opcode == 4'd6) ALUOp = 8;
        else if (opcode == 4'd0) ALUOp = 9;
        else if (opcode == 4'd1) ALUOp = 10;
        else if (opcode == 4'd2) ALUOp = 11;
        else if (opcode == 4'd3) ALUOp = 12;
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
    assign bcond = OP == 9  ? (C != 0) :
                   OP == 10 ? (C == 0) :
                   OP == 11 ? (C > 0)  :
                   OP == 12 ? (C < 0)  : 0;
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

    localparam [1:0] PH_FETCH = 2'd0, PH_EXEC = 2'd1, PH_MEM = 2'd2, PH_HALT = 2'd3;

    reg [1:0]  phase;
    reg [15:0] pc;
    reg [15:0] ir;

    wire [3:0] op  = ir[15:12];
    wire [1:0] f_rs = ir[11:10];
    wire [1:0] f_rt = ir[9:8];
    wire [1:0] f_rd = ir[7:6];
    wire [5:0] fn  = ir[5:0];
    wire [15:0] simm = {{8{ir[7]}}, ir[7:0]};

    wire c_regdst, c_jump, c_branch, c_memread, c_memtoreg, c_memwrite, c_alusrc, c_regwrite, c_openport;
    wire [3:0] c_aluop;
    Ref_Control u_ctl (.opcode(op), .func(fn), .RegDst(c_regdst), .Jump(c_jump), .Branch(c_branch),
                       .MemRead(c_memread), .MemtoReg(c_memtoreg), .ALUOp(c_aluop), .MemWrite(c_memwrite),
                       .ALUSrc(c_alusrc), .RegWrite(c_regwrite), .OpenPort(c_openport));

    wire is_r   = (op == 4'd15);
    wire is_lwd = (op == 4'd7);
    wire is_swd = (op == 4'd8);
    wire is_mem = is_lwd | is_swd;
    wire is_jal = (op == 4'd10);
    wire is_jrl = is_r & (fn == 6'd26);
    wire is_jpr = is_r & (fn == 6'd25);
    wire is_hlt = is_r & (fn == 6'd29);
    // registers written by an instruction: ALU group, immediates, LWD, JAL, JRL (JPR, WWD, stores, branches, JMP do not write)
    wire writes_rf = (op == 4'd4) | (op == 4'd5) | (op == 4'd6) | is_lwd | is_jal | (is_r & ((fn < 6'd8) | is_jrl));
    wire [1:0] dest = is_jal ? 2'd3 : (c_regdst ? f_rd : f_rt);

    wire [15:0] rf_a, rf_b, alu_c;
    wire alu_bcond;
    wire [15:0] alu_in_b = c_alusrc ? simm : rf_b;
    Ref_ALU u_alu (.A(rf_a), .B(alu_in_b), .OP(c_aluop), .C(alu_c), .bcond(alu_bcond));

    wire [15:0] pc_plus1 = pc + 16'd1;
    wire [15:0] next_pc = c_jump ? {pc[15:12], ir[11:0]} :
                          (is_jpr | is_jrl) ? rf_a :
                          (c_branch & alu_bcond) ? (pc + simm) : pc_plus1;

    wire exec_commit = (phase == PH_EXEC) & ~is_mem & ~is_hlt;
    wire mem_commit  = (phase == PH_MEM) & inputReady;
    wire commit      = exec_commit | mem_commit;

    wire [15:0] wb_data = (is_jal | is_jrl) ? pc_plus1 : (is_lwd ? data : alu_c);

    Ref_RF u_rf (.write(commit & writes_rf), .clk(clk), .reset_n(reset_n),
                 .addr1(f_rs), .addr2(f_rt), .addr3(dest), .data1(rf_a), .data2(rf_b), .data3(wb_data));

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            phase    <= PH_FETCH;
            pc       <= 16'd0;
            ir       <= 16'd0;
            num_inst <= 16'd0;
        end else begin
            case (phase)
                PH_FETCH: if (inputReady) begin
                    ir    <= data;
                    phase <= PH_EXEC;
                end
                PH_EXEC: begin
                    if (is_hlt)      phase <= PH_HALT;
                    else if (is_mem) phase <= PH_MEM;
                    else begin
                        pc       <= next_pc;
                        num_inst <= num_inst + 16'd1;
                        phase    <= PH_FETCH;
                    end
                end
                PH_MEM: if (inputReady) begin
                    pc       <= next_pc;
                    num_inst <= num_inst + 16'd1;
                    phase    <= PH_FETCH;
                end
                default: ;
            endcase
        end
    end

    assign readM       = reset_n & ((phase == PH_FETCH) | ((phase == PH_MEM) & is_lwd));
    assign address     = (phase == PH_MEM) ? alu_c : pc;
    assign data        = ((phase == PH_MEM) & is_swd) ? rf_b : 16'bz;
    assign output_port = ((phase == PH_EXEC) & c_openport) ? rf_a : 16'bz;

    // ---- debug taps for the testbench (hierarchical reads from tb only; not part of the interface) ----
    wire dbg_fetch    = reset_n & (phase == PH_FETCH);                         // fetch window: readM=1, address=PC
    wire dbg_mem      = reset_n & (phase == PH_MEM);                           // memory-access window of LWD / SWD
    wire dbg_lwd      = is_lwd;
    wire dbg_swd      = is_swd;
    wire dbg_exec_mem = reset_n & (phase == PH_EXEC) & is_mem;                 // exec cycle of LWD/SWD (readM/address/data not pinned down by the prompt)
    wire dbg_halt     = reset_n & ((phase == PH_HALT) | ((phase == PH_EXEC) & is_hlt));  // HLT executing / halted (behaviour not pinned down)
    wire dbg_commit   = reset_n & commit;                                      // instruction completes at the next edge
    wire dbg_taken    = c_branch & alu_bcond;
    wire [15:0] dbg_ir = ir;
    wire [15:0] dbg_ra = rf_a;
    wire [15:0] dbg_rb = rf_b;
    // instruction words the testbench is allowed to execute (RWD and the undefined opcodes / functions are never used)
    wire dbg_legal = (op <= 4'd10) | (is_r & ((fn <= 6'd7) | (fn == 6'd25) | (fn == 6'd26) | (fn == 6'd28) | (fn == 6'd29) | (fn == 6'd30) | (fn == 6'd31)));
    wire dbg_illegal  = reset_n & (phase == PH_EXEC) & ~dbg_legal;
endmodule
