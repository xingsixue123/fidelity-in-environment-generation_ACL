module RefModule(input clk, rst, we_i, input logic [4:0] waddr_i, raddr_i,
    input logic [31:0] data_i, excepttype_i, current_inst_addr_i,
    input logic [5:0] int_i, input is_in_delayslot_i,
    output reg [31:0] data_o, count_o, compare_o, status_o, cause_o, epc_o,
    config_o, prid_o, output logic timer_int_o);
    logic exception, eret;
    assign exception = (excepttype_i == 32'h1) || (excepttype_i == 32'h8) ||
                       (excepttype_i == 32'ha) || (excepttype_i == 32'hc) ||
                       (excepttype_i == 32'hd);
    assign eret = (excepttype_i == 32'he);

    always_ff @(posedge clk) begin
        if (rst) begin
            count_o <= 0; compare_o <= 0; status_o <= 32'h10000000;
            cause_o <= 0; epc_o <= 0; config_o <= 32'h00008000;
            prid_o <= 32'h004C0102; timer_int_o <= 0;
        end else begin
            count_o <= (we_i && waddr_i == 5'd9) ? data_i : count_o + 1;
            if (we_i && waddr_i == 5'd11) begin compare_o <= data_i; timer_int_o <= 0; end
            else if (compare_o != 0 && count_o == compare_o) timer_int_o <= 1;

            if (eret) status_o[1] <= 0;
            else if (exception) status_o[1] <= 1;
            else if (we_i && waddr_i == 5'd12) status_o <= data_i;

            cause_o[15:10] <= int_i;
            if (we_i && waddr_i == 5'd13) begin
                cause_o[9:8] <= data_i[9:8];
                cause_o[22] <= data_i[22];
                cause_o[23] <= data_i[23];
            end
            if (exception) begin
                case (excepttype_i)
                    32'h1: cause_o[6:2] <= 0;
                    32'h8: cause_o[6:2] <= 5'd8;
                    32'ha: cause_o[6:2] <= 5'd10;
                    32'hc: cause_o[6:2] <= 5'd12;
                    default: cause_o[6:2] <= 5'd13;
                endcase
                if (excepttype_i == 32'h1 || !status_o[1]) begin
                    cause_o[31] <= is_in_delayslot_i;
                    epc_o <= is_in_delayslot_i ? current_inst_addr_i - 4 : current_inst_addr_i;
                end
            end
            if (we_i && waddr_i == 5'd14 && !exception && !eret) epc_o <= data_i;
        end
    end

    always @(*) begin
        if (rst) data_o = 0;
        else case (raddr_i)
            5'd9: data_o = count_o;
            5'd11: data_o = compare_o;
            5'd12: data_o = status_o;
            5'd13: data_o = cause_o;
            5'd14: data_o = epc_o;
            5'd15: data_o = prid_o;
            5'd16: data_o = config_o;
            default: data_o = data_o;
        endcase
    end
endmodule
