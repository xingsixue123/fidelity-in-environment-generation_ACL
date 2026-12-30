// Reference model of the simplified 16-bit multi-cycle CPU (no macros, no provided-module names used).
// Execution flow (matches the prompt's "CPU Execution Flow"):
//   FETCH : readM=1, address=PC; at the clock edge with inputReady=1 the instruction is captured -> EXEC
//   EXEC  : one cycle, readM=0, address=PC; WWD drives output_port with rs. For instructions without memory
//           access the next edge writes the register file, updates PC and num_inst and returns to FETCH
//           (readM=1, address=nextPC). LWD/SWD go on to MEM.
//   MEM   : address = rs+sext(imm); LWD: readM=1, SWD: drives rt on the data bus; the edge with inputReady=1
//           completes the instruction (LWD writes the register, PC+1, num_inst+1) -> FETCH.
// reset_n is asynchronous active low: PC, num_inst, register file cleared, readM forced to 0 while low and the
// fetch of address 0 starts as soon as reset_n is high (readM = reset_n & fetch/load state is combinational).
module RefModule (
    output        readM,
    output [15:0] address,
    inout  [15:0] data,
    input         inputReady,
    input         reset_n,
    input         clk,
    output reg [15:0] num_inst,
    output [15:0] output_port
);
    localparam [1:0] S_FETCH = 2'd0, S_EXEC = 2'd1, S_MEM = 2'd2;

    reg [1:0]  state;
    reg [15:0] pc, ir;
    reg [15:0] rf [0:3];

    wire [3:0]  op   = ir[15:12];
    wire [1:0]  rs   = ir[11:10];
    wire [1:0]  rt   = ir[9:8];
    wire [1:0]  rd   = ir[7:6];
    wire [7:0]  imm  = ir[7:0];
    wire [5:0]  func = ir[5:0];
    wire [15:0] simm = {{8{imm[7]}}, imm};
    wire [15:0] a    = rf[rs];
    wire [15:0] b    = rf[rt];
    wire [15:0] pc1  = pc + 16'd1;

    wire is_r   = (op == 4'd15);
    wire is_lwd = (op == 4'd7);
    wire is_swd = (op == 4'd8);
    wire is_mem = is_lwd | is_swd;
    wire is_jmp = (op == 4'd9);
    wire is_jal = (op == 4'd10);
    wire is_jpr = is_r && (func == 6'd25);
    wire is_jrl = is_r && (func == 6'd26);
    wire is_wwd = is_r && (func == 6'd28);

    reg [15:0] alu;
    always @(*) begin
        alu = 16'h0000;
        case (op)
            4'd15: begin
                case (func)
                    6'd0: alu = a + b;
                    6'd1: alu = a - b;
                    6'd2: alu = a & b;
                    6'd3: alu = a | b;
                    6'd4: alu = ~a;
                    6'd5: alu = (~a) + 16'd1;
                    6'd6: alu = a << 1;
                    6'd7: alu = $signed(a) >>> 1;
                    default: alu = 16'h0000;
                endcase
            end
            4'd4: alu = a + simm;
            4'd5: alu = a | simm;
            4'd6: alu = {imm, 8'h00};
            default: alu = 16'h0000;
        endcase
    end

    reg br_taken;
    always @(*) begin
        case (op)
            4'd0:    br_taken = (a != b);
            4'd1:    br_taken = (a == b);
            4'd2:    br_taken = ($signed(a) > 0);
            4'd3:    br_taken = ($signed(a) < 0);
            default: br_taken = 1'b0;
        endcase
    end

    wire [15:0] next_pc = (is_jmp || is_jal) ? {pc[15:12], ir[11:0]} :
                          (is_jpr || is_jrl) ? a :
                          br_taken           ? (pc + simm) : pc1;

    wire wen_ex = (is_r && (func <= 6'd7 || is_jrl)) || (op == 4'd4) || (op == 4'd5) || (op == 4'd6) || is_jal;
    wire [1:0]  waddr = is_jal ? 2'd3 : (is_r ? rd : rt);
    wire [15:0] wdata = (is_jal || is_jrl) ? pc1 : alu;

    integer i;
    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state    <= S_FETCH;
            pc       <= 16'd0;
            ir       <= 16'd0;
            num_inst <= 16'd0;
            for (i = 0; i < 4; i = i + 1) rf[i] <= 16'd0;
        end else begin
            case (state)
                S_FETCH: if (inputReady) begin
                    ir    <= data;
                    state <= S_EXEC;
                end
                S_EXEC: begin
                    if (is_mem) begin
                        state <= S_MEM;
                    end else begin
                        if (wen_ex) rf[waddr] <= wdata;
                        pc       <= next_pc;
                        num_inst <= num_inst + 16'd1;
                        state    <= S_FETCH;
                    end
                end
                S_MEM: if (inputReady) begin
                    if (is_lwd) rf[rt] <= data;
                    pc       <= pc1;
                    num_inst <= num_inst + 16'd1;
                    state    <= S_FETCH;
                end
                default: state <= S_FETCH;
            endcase
        end
    end

    assign readM       = reset_n && ((state == S_FETCH) || ((state == S_MEM) && is_lwd));
    assign address     = (state == S_MEM) ? (a + simm) : pc;
    assign data        = ((state == S_MEM) && is_swd) ? b : 16'bz;
    assign output_port = ((state == S_EXEC) && is_wwd) ? a : 16'bz;
endmodule
