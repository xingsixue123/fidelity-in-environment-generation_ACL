module RefModule(
    input  logic clk,
    input  logic rst,
    input  logic we_i,
    input  logic [4:0] waddr_i,
    input  logic [4:0] raddr_i,
    input  logic [31:0] data_i,
    input  logic [31:0] excepttype_i,
    input  logic [5:0] int_i,
    input  logic [31:0] current_inst_addr_i,
    input  logic is_in_delayslot_i,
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
    always_ff @(posedge clk or posedge rst) begin
        if (rst) begin
            count_o <= 0; compare_o <= 0; status_o <= 32'h10000000;
            cause_o <= 0; epc_o <= 0; timer_int_o <= 0;
        end else begin
            count_o <= count_o + 1;
            if (we_i) begin
                case (waddr_i)
                    5'd9: count_o <= data_i;
                    5'd11: begin compare_o <= data_i; timer_int_o <= 0; end
                    5'd12: status_o <= data_i;
                    5'd13: cause_o[9:0] <= data_i[9:0];
                    5'd14: epc_o <= data_i;
                endcase
            end
            cause_o[15:10] <= int_i;
            if (compare_o != 0 && count_o == compare_o) timer_int_o <= 1;
            if (excepttype_i == 32'h0000000e) status_o[1] <= 0;
            else if (excepttype_i == 32'h00000001 || excepttype_i == 32'h00000008 ||
                     excepttype_i == 32'h0000000a || excepttype_i == 32'h0000000c ||
                     excepttype_i == 32'h0000000d) begin
                status_o[1] <= 1;
                case (excepttype_i)
                    32'h00000008: cause_o[6:2] <= 5'd8;
                    32'h0000000a: cause_o[6:2] <= 5'd10;
                    32'h0000000c: cause_o[6:2] <= 5'd12;
                    32'h0000000d: cause_o[6:2] <= 5'd13;
                    default: cause_o[6:2] <= 5'd0;
                endcase
                if (excepttype_i == 32'h00000001 || !status_o[1]) begin
                    if (is_in_delayslot_i) begin cause_o[31] <= 1; epc_o <= current_inst_addr_i - 4; end
                    else begin cause_o[31] <= 0; epc_o <= current_inst_addr_i; end
                end
            end
        end
    end

    always_comb begin
        config_o = 32'h00008000;
        prid_o = 32'h004C0102;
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
