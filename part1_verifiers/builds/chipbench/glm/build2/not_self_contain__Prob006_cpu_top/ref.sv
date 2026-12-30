module RefModule(
    output logic readM,
    output logic [15:0] address,
    inout wire [15:0] data,
    input inputReady,
    input reset_n,
    input clk,
    output logic [15:0] num_inst,
    output logic [15:0] output_port
);
    typedef enum logic [1:0] {RESET, FETCH, EXECUTE, HALT} state_t;
    state_t state;
    logic [15:0] pc, next_pc, instruction;
    logic [15:0] regs [0:3];
    logic [3:0] opcode;
    logic [1:0] rs, rt, rd;
    logic [5:0] func;
    logic [7:0] imm;
    logic [15:0] imm_signed, result;
    logic write_reg, is_wwd, branch_taken;
    logic [1:0] write_dest;

    assign opcode = instruction[15:12];
    assign rs = instruction[11:10];
    assign rt = instruction[9:8];
    assign rd = instruction[7:6];
    assign imm = instruction[7:0];
    assign imm_signed = {{8{instruction[7]}}, instruction[7:0]};
    assign func = instruction[5:0];
    assign is_wwd = (opcode == 4'hf) && (func == 6'd28);

    always_comb begin
        write_reg = 0;
        write_dest = rd;
        branch_taken = 0;
        case (opcode)
            4'h0: begin write_reg = (regs[rs] != regs[rt]); next_pc = pc + imm_signed; end
            4'h1: begin write_reg = (regs[rs] == regs[rt]); next_pc = pc + imm_signed; end
            4'h2: begin write_reg = ($signed(regs[rs]) > 0); next_pc = pc + imm_signed; end
            4'h3: begin write_reg = ($signed(regs[rs]) < 0); next_pc = pc + imm_signed; end
            4'h4: begin result = regs[rs] + imm_signed; write_reg = 1; write_dest = rt; next_pc = pc + 1; end
            4'h5: begin result = regs[rs] | imm; write_reg = 1; write_dest = rt; next_pc = pc + 1; end
            4'h6: begin result = {imm, 8'b0}; write_reg = 1; write_dest = rt; next_pc = pc + 1; end
            4'h9: begin next_pc = {pc[15:12], instruction[11:0]}; end
            4'ha: begin result = pc + 1; write_reg = 1; write_dest = 2'd3; next_pc = {pc[15:12], instruction[11:0]}; end
            4'hf: begin
                next_pc = pc + 1;
                case (func)
                    6'd0: result = regs[rs] + regs[rt];
                    6'd1: result = regs[rs] - regs[rt];
                    6'd2: result = regs[rs] & regs[rt];
                    6'd3: result = regs[rs] | regs[rt];
                    6'd4: result = ~regs[rs];
                    6'd5: result = -regs[rs];
                    6'd6: result = regs[rs] << 1;
                    6'd7: result = $signed(regs[rs]) >>> 1;
                    6'd25: next_pc = regs[rs];
                    6'd26: begin result = pc + 1; write_reg = 1; write_dest = rd; next_pc = regs[rs]; end
                    6'd29: next_pc = pc;
                    6'd27: begin result = data; write_reg = 1; write_dest = rd; end
                    default: result = regs[rs];
                endcase
                if (func < 8 || func == 6'd26 || func == 6'd27) write_reg = 1;
            end
            default: next_pc = pc + 1;
        endcase
        if (opcode < 4 || opcode == 4'h9 || opcode == 4'ha ||
            (opcode == 4'hf && (func == 6'd25 || func == 6'd26 || func == 6'd29)))
            write_reg = 0;
        if (opcode < 4) branch_taken = write_reg;
    end

    always_ff @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state <= RESET; pc <= 0; num_inst <= 0; readM <= 0; address <= 0;
            instruction <= 0;
            for (integer init_i = 0; init_i < 4; init_i++) regs[init_i] <= 0;
        end else begin
            case (state)
                RESET: begin
                    pc <= 0; num_inst <= 0; readM <= 1; address <= 0; state <= FETCH;
                end
                FETCH: begin
                    if (inputReady) begin
                        instruction <= data;
                        readM <= 0; address <= pc; state <= EXECUTE;
                    end
                end
                EXECUTE: begin
                    if (write_reg) regs[write_dest] <= result;
                    pc <= next_pc;
                    num_inst <= num_inst + 1;
                    readM <= 1; address <= next_pc; state <= FETCH;
                end
                HALT: begin
                    readM <= 0; address <= pc;
                end
            endcase
            if (state == EXECUTE && opcode == 4'hf && func == 6'd29) state <= HALT;
        end
    end

    assign output_port = (state == EXECUTE && is_wwd) ? regs[rs] : 16'bz;
endmodule
