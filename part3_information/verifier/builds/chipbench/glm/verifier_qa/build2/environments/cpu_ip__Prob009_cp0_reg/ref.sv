module RefModule(input clk, input rst, input we_i, input [4:0] waddr_i, input [4:0] raddr_i,
                 input [31:0] data_i, input [31:0] excepttype_i, input [5:0] int_i,
                 input [31:0] current_inst_addr_i, input is_in_delayslot_i,
                 output reg [31:0] data_o, output reg [31:0] count_o,
                 output reg [31:0] compare_o, output reg [31:0] status_o,
                 output reg [31:0] cause_o, output reg [31:0] epc_o,
                 output reg [31:0] config_o, output reg [31:0] prid_o,
                 output reg timer_int_o);
reg [31:0] next_status, next_cause, next_epc;
always @(posedge clk) begin
    if (rst) begin
        count_o <= 32'd0; compare_o <= 32'd0; status_o <= 32'h10000000;
        cause_o <= 32'd0; epc_o <= 32'd0; config_o <= 32'h00008000;
        prid_o <= 32'h004C0102;
    end else begin
        next_status = status_o; next_cause = cause_o; next_epc = epc_o;
        if (we_i && waddr_i == 5'd9) count_o <= data_i;
        else count_o <= count_o + 32'd1;
        if (we_i && waddr_i == 5'd11) compare_o <= data_i;
        if (we_i && waddr_i == 5'd12) next_status = data_i;
        if (we_i && waddr_i == 5'd13) begin
            next_cause[9:8] = data_i[9:8];
            next_cause[22] = data_i[22];
            next_cause[23] = data_i[23];
        end
        if (we_i && waddr_i == 5'd14) next_epc = data_i;
        if (excepttype_i == 32'h1) begin
            next_status[1] = 1'b1; next_cause[6:2] = 5'd0;
        end else if (excepttype_i == 32'h8) begin
            next_status[1] = 1'b1; next_cause[6:2] = 5'd8;
        end else if (excepttype_i == 32'ha) begin
            next_status[1] = 1'b1; next_cause[6:2] = 5'd10;
        end else if (excepttype_i == 32'hc) begin
            next_status[1] = 1'b1; next_cause[6:2] = 5'd12;
        end else if (excepttype_i == 32'hd) begin
            next_status[1] = 1'b1; next_cause[6:2] = 5'd13;
        end else if (excepttype_i == 32'he) begin
            next_status[1] = 1'b0;
        end
        if (excepttype_i != 32'h1 && excepttype_i != 32'he && !status_o[1]) begin
            next_epc = is_in_delayslot_i ? current_inst_addr_i - 32'd4 : current_inst_addr_i;
            next_cause[31] = is_in_delayslot_i;
        end
        status_o <= next_status; cause_o <= next_cause; epc_o <= next_epc;
        cause_o[15:10] <= int_i;
    end
end
always @* begin
    if (rst) data_o = 32'd0;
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
always @* timer_int_o = (compare_o != 0) && (count_o == compare_o);
endmodule
