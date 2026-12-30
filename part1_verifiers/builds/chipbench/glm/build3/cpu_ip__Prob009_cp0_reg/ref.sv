module RefModule (
    input wire clk,
    input logic rst,
    input logic we_i,
    input logic [4:0] waddr_i,
    input logic [4:0] raddr_i,
    input logic [31:0] data_i,
    input logic [31:0] excepttype_i,
    input logic [5:0] int_i,
    input logic [31:0] current_inst_addr_i,
    input logic is_in_delayslot_i,
    output logic [31:0] data_o,
    output logic [31:0] count_o,
    output logic [31:0] compare_o,
    output logic [31:0] status_o,
    output logic [31:0] cause_o,
    output logic [31:0] epc_o,
    output logic [31:0] config_o,
    output logic [31:0] prid_o,
    output logic timer_int_o
);
    logic [31:0] status_next, cause_next, epc_next;
    always_comb begin
        status_next = status_o;
        cause_next = cause_o;
        cause_next[9:8] = int_i[1:0];
        cause_next[31] = is_in_delayslot_i;
        if (status_o[1] && excepttype_i != 32'he) begin
            cause_next[9:8] = int_i[1:0];
            cause_next[31] = cause_o[31];
        end else if (excepttype_i == 32'h1) begin
            status_next[1] = 1;
            cause_next[6:2] = 0;
        end else if (excepttype_i == 32'h8) begin
            epc_next = is_in_delayslot_i ? current_inst_addr_i - 4 : current_inst_addr_i;
            status_next[1] = 1;
            cause_next[6:2] = 8;
        end else if (excepttype_i == 32'ha) begin
            epc_next = is_in_delayslot_i ? current_inst_addr_i - 4 : current_inst_addr_i;
            status_next[1] = 1;
            cause_next[6:2] = 10;
        end else if (excepttype_i == 32'hc) begin
            epc_next = is_in_delayslot_i ? current_inst_addr_i - 4 : current_inst_addr_i;
            status_next[1] = 1;
            cause_next[6:2] = 12;
        end else if (excepttype_i == 32'hd) begin
            epc_next = is_in_delayslot_i ? current_inst_addr_i - 4 : current_inst_addr_i;
            status_next[1] = 1;
            cause_next[6:2] = 13;
        end else if (excepttype_i == 32'he) begin
            status_next[1] = 0;
        end
    end
    always_ff @(posedge clk) begin
        if (rst) begin
            count_o <= 0;
            compare_o <= 0;
            status_o <= 32'h10000000;
            cause_o <= 0;
            epc_o <= 0;
            timer_int_o <= 0;
        end else begin
            count_o <= (we_i && waddr_i == 5'd9) ? data_i : count_o + 1;
            compare_o <= (we_i && waddr_i == 5'd11) ? data_i : compare_o;
            status_o <= (we_i && waddr_i == 5'd12) ? data_i : status_next;
            cause_o <= (we_i && waddr_i == 5'd13) ? data_i : cause_next;
            epc_o <= (we_i && waddr_i == 5'd14) ? data_i : epc_next;
            timer_int_o <= (we_i && waddr_i == 5'd11) ? 0 : ((compare_o != 0 && count_o == compare_o) ? 1 : timer_int_o);
        end
    end
    assign config_o = 32'h00008000;
    assign prid_o = 32'h004C0102;
    always_comb begin
        if (rst) data_o = 0;
        else case (raddr_i)
            5'd9: data_o = count_o;
            5'd11: data_o = compare_o;
            5'd12: data_o = status_o;
            5'd13: data_o = cause_o;
            5'd14: data_o = epc_o;
            5'd15: data_o = prid_o;
            5'd16: data_o = config_o;
            default: data_o = 0;
        endcase
    end
endmodule

