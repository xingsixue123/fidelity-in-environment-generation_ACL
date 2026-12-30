module RefModule(
    output logic readM,
    output logic [15:0] address,
    inout wire [15:0] data,
    input  logic inputReady,
    input  logic reset_n,
    input  logic clk,
    output logic [15:0] num_inst,
    output logic [15:0] output_port
);
    logic [15:0] pc, instruction, alu_result, write_data, dataReg, nextPC;
    logic [1:0] rs, rt, rd;
    logic [3:0] opcode;
    logic [5:0] func;
    logic [7:0] imm;
    logic RegDst, Jump, Branch, MemRead, MemtoReg, MemWrite, ALUSrc, RegWrite, OpenPort;
    logic [3:0] ALUOp;
    logic [15:0] a_val, b_val;
    logic [15:0] rf [0:3];
    logic bcond, branch_taken, fetch_done, execute_done, mem_done;
    logic [1:0] write_addr;
    logic [15:0] mem [0:65535];

    always_comb begin
        opcode = instruction[15:12];
        rs = instruction[11:10];
        rt = instruction[9:8];
        rd = instruction[7:6];
        imm = instruction[7:0];
        func = instruction[5:0];
        RegDst = (opcode == 4'hf);
        Jump = (opcode == 4'h9 || opcode == 4'ha);
        Branch = (opcode <= 4'h3);
        MemRead = (opcode == 4'h7 || opcode == 4'h8);
        MemtoReg = (opcode == 4'h7);
        MemWrite = (opcode == 4'h8);
        ALUSrc = !(opcode == 4'hf || opcode == 4'h0 || opcode == 4'h1);
        RegWrite = !(opcode == 4'h8 || (opcode <= 4'h3) || opcode == 4'h9 ||
                     (opcode == 4'hf && func == 6'd28));
        OpenPort = (opcode == 4'hf && func == 6'd28);
        a_val = rf[rs];
        b_val = rf[rt];
        write_addr = RegDst ? rd : rt;
        branch_taken = Branch &&
            ((opcode == 0 && a_val != b_val) || (opcode == 1 && a_val == b_val) ||
             (opcode == 2 && $signed(a_val) > 0) || (opcode == 3 && $signed(a_val) < 0));
        nextPC = Jump ? {pc[15:12], instruction[11:0]} : (branch_taken ? pc + {{8{instruction[7]}}, instruction[7:0]} : pc + 16'd1);
    end

    always_comb begin
        case (ALUOp)
            4'd0: alu_result = a_val + (ALUSrc ? {{8{imm[7]}}, imm} : b_val);
            4'd1: alu_result = a_val - b_val;
            4'd2: alu_result = a_val & b_val;
            4'd3: alu_result = a_val | (ALUSrc ? {{8{imm[7]}}, imm} : b_val);
            4'd4: alu_result = ~a_val;
            4'd5: alu_result = -a_val;
            4'd6: alu_result = a_val << 1;
            4'd7: alu_result = $signed(a_val) >>> 1;
            4'd8: alu_result = {{8{imm[7]}}, imm, 8'b0};
            default: alu_result = 'x;
        endcase
    end

    typedef enum logic [2:0] {RESET, FETCH, EXECUTE, MEM} state_t;
    state_t state;
    always_ff @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            pc <= 0; num_inst <= 0; readM <= 0; address <= 0;
            output_port <= 16'bz; state <= RESET; fetch_done <= 0; execute_done <= 0; mem_done <= 0;
            rf[0] <= 0; rf[1] <= 0; rf[2] <= 0; rf[3] <= 0;
        end else begin
            output_port <= 16'bz;
            case (state)
                RESET: begin state <= FETCH; readM <= 1; address <= 0; end
                FETCH: if (inputReady) begin
                    instruction <= data; fetch_done <= 1; readM <= 0; state <= EXECUTE;
                end
                EXECUTE: begin
                    if (MemRead) begin readM <= !MemWrite; address <= alu_result; state <= MEM; end
                    else begin
                        if (OpenPort) output_port <= a_val;
                        if (opcode == 4'hf && func == 6'd27 && inputReady) rf[write_addr] <= data;
                        else if (RegWrite) rf[write_addr] <= alu_result;
                        if (opcode == 4'hf && func == 6'd26) rf[rd] <= pc + 1;
                        if (opcode == 4'ha) rf[3] <= pc + 1;
                        pc <= nextPC; num_inst <= num_inst + 1;
                        readM <= 1; address <= nextPC; state <= FETCH;
                    end
                end
                MEM: if (inputReady) begin
                    if (MemtoReg) rf[write_addr] <= data;
                    pc <= nextPC; num_inst <= num_inst + 1; readM <= 1; address <= nextPC; state <= FETCH;
                end
            endcase
        end
    end

    assign data = (state == MEM && MemWrite && inputReady) ? b_val : 16'bz;
endmodule
