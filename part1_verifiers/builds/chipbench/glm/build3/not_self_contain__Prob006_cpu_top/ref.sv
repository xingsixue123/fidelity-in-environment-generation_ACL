module RefModule (
    input wire clk,
    input logic reset_n,
    input logic inputReady,
    input logic [15:0] data,
    output logic readM,
    output logic [15:0] address,
    output logic [15:0] num_inst,
    output logic [15:0] output_port
);
    logic [15:0] pc;
    logic [15:0] instruction;
    logic [15:0] alu_result;
    logic [15:0] data_reg;
    logic [15:0] rf [0:3];
    logic [1:0] rs, rt, rd;
    logic [3:0] opcode;
    logic [5:0] func;
    logic [7:0] imm;
    logic write_reg, open_port, mem_write, mem_read, alu_src, reg_dst, jump, branch, memtoreg;
    logic [3:0] alu_op;
    logic [15:0] src_a, src_b;
    logic [15:0] alu_c;
    logic bcond;
    logic [15:0] next_pc;
    logic [1:0] dst;
    logic [15:0] write_data;
    logic [15:0] pc_plus_one;
    logic [15:0] branch_target;
    logic [15:0] jump_target;
    logic [15:0] reg_rs, reg_rt;
    logic [15:0] store_data;
    logic [15:0] load_data;
    logic [15:0] data_out;
    logic [15:0] output_port_next;

    always_comb begin
        opcode = instruction[15:12];
        rs = instruction[11:10];
        rt = instruction[9:8];
        rd = instruction[7:6];
        imm = instruction[7:0];
        func = instruction[5:0];
        reg_dst = (opcode == 4'd15);
        jump = (opcode == 4'd9 || opcode == 4'd10);
        branch = (opcode <= 4'd3);
        mem_read = (opcode == 4'd7 || opcode == 4'd8);
        memtoreg = (opcode == 4'd7);
        mem_write = (opcode == 4'd8);
        alu_src = !(opcode == 4'd15 || opcode == 4'd0 || opcode == 4'd1);
        write_reg = !(opcode == 4'd8 || opcode == 4'd0 || opcode == 4'd1 || opcode == 4'd2 || opcode == 4'd3 || opcode == 4'd9 || (opcode == 4'd15 && func == 6'd28));
        open_port = (opcode == 4'd15 && func == 6'd28);
    end
    always_comb begin
        case (opcode)
            4'd4, 4'd7, 4'd8: alu_op = 4'd0;
            4'd5: alu_op = 4'd3;
            4'd6: alu_op = 4'd8;
            4'd0: alu_op = 4'd9;
            4'd1: alu_op = 4'd10;
            4'd2: alu_op = 4'd11;
            4'd3: alu_op = 4'd12;
            4'd15: alu_op = func[3:0];
            default: alu_op = 4'd15;
        endcase
    end
    always_comb begin
        case (alu_op)
            4'd0: alu_c = src_a + src_b;
            4'd1: alu_c = src_a - src_b;
            4'd2: alu_c = src_a & src_b;
            4'd3: alu_c = src_a | src_b;
            4'd4: alu_c = ~src_a;
            4'd5: alu_c = ~src_a + 1;
            4'd6: alu_c = src_a << 1;
            4'd7: alu_c = $signed(src_a) >>> 1;
            4'd8: alu_c = {src_b[7:0], 8'b0};
            4'd9: alu_c = src_a - src_b;
            4'd10: alu_c = src_a - src_b;
            4'd11: alu_c = src_a;
            4'd12: alu_c = src_a;
            default: alu_c = 16'b0;
        endcase
        case (alu_op)
            4'd9: bcond = (alu_c != 0);
            4'd10: bcond = (alu_c == 0);
            4'd11: bcond = ($signed(alu_c) > 0);
            4'd12: bcond = ($signed(alu_c) < 0);
            default: bcond = 0;
        endcase
    end
    always_comb begin
        src_a = rf[rs];
        src_b = alu_src ? {{8{imm[7]}}, imm} : rf[rt];
    end
    always_comb begin
        pc_plus_one = pc + 1;
        branch_target = pc + {{8{imm[7]}}, imm};
        jump_target = {pc[15:12], instruction[11:0]};
        next_pc = jump ? jump_target : ((branch && bcond) ? branch_target : pc_plus_one);
    end
    always_comb begin
        dst = reg_dst ? rd : rt;
        write_data = memtoreg ? data_reg : alu_c;
        output_port_next = rf[rs];
    end
    always_ff @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            pc <= 0;
            num_inst <= 0;
            readM <= 0;
            address <= 0;
            instruction <= 0;
            data_reg <= 0;
            output_port <= 16'bz;
            for (int i = 0; i < 4; i++) rf[i] <= 0;
        end else begin
            if (readM && inputReady) begin
                instruction <= data;
                readM <= 0;
            end else if (mem_read && inputReady) begin
                if (mem_write) begin
                    readM <= 0;
                    readM <= 0;
                end else begin
                    data_reg <= 16'b0;
                    readM <= 0;
                end
            end else begin
                readM <= 1;
                address <= pc;
                pc <= next_pc;
                num_inst <= num_inst + 1;
        case (dst)
            2'd0: if (write_reg) rf[0] <= write_data;
            2'd1: if (write_reg) rf[1] <= write_data;
            2'd2: if (write_reg) rf[2] <= write_data;
            2'd3: if (write_reg) rf[3] <= write_data;
        endcase
                if (opcode == 4'd15 && func == 6'd28) output_port <= output_port_next;
                else output_port <= 16'bz;
            end
        end
    end
endmodule

