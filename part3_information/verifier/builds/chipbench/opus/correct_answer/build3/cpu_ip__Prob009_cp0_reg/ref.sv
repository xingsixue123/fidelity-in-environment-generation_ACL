// Reference model: MIPS CP0 registers (all registers update on the rising edge of clk).
// Notes on unspecified behaviour (the testbench avoids or does not compare these):
//  - which CAUSE bits a write to address 13 modifies is not specified (the testbench never writes CAUSE);
//  - the priority between a STATUS/EPC write and an exception in the same cycle is not specified
//    (never stimulated);
//  - data_o for a read address other than 9/11/12/13/14/15/16 is not specified ('x here).
module RefModule (
    input             clk,
    input             rst,
    input             we_i,
    input      [4:0]  waddr_i,
    input      [4:0]  raddr_i,
    input      [31:0] data_i,
    input      [31:0] excepttype_i,
    input      [5:0]  int_i,
    input      [31:0] current_inst_addr_i,
    input             is_in_delayslot_i,
    output reg [31:0] data_o,
    output reg [31:0] count_o,
    output reg [31:0] compare_o,
    output reg [31:0] status_o,
    output reg [31:0] cause_o,
    output reg [31:0] epc_o,
    output reg [31:0] config_o,
    output reg [31:0] prid_o,
    output reg        timer_int_o
);
    task automatic take_exception(input [4:0] code, input bit always_epc);
        if (always_epc || !status_o[1]) begin
            cause_o[31] <= is_in_delayslot_i;
            epc_o       <= is_in_delayslot_i ? current_inst_addr_i - 32'd4 : current_inst_addr_i;
        end
        status_o[1]  <= 1'b1;
        cause_o[6:2] <= code;
    endtask

    always @(posedge clk) begin
        if (rst) begin
            count_o     <= 32'd0;
            compare_o   <= 32'd0;
            status_o    <= 32'h10000000;
            cause_o     <= 32'd0;
            epc_o       <= 32'd0;
            config_o    <= 32'h00008000;
            prid_o      <= 32'h004C0102;
            timer_int_o <= 1'b0;
        end else begin
            count_o         <= count_o + 32'd1;
            cause_o[15:10]  <= int_i;
            if (compare_o != 32'd0 && count_o == compare_o)
                timer_int_o <= 1'b1;
            if (we_i) begin
                case (waddr_i)
                    5'd9:  count_o <= data_i;
                    5'd11: begin compare_o <= data_i; timer_int_o <= 1'b0; end
                    5'd12: status_o <= data_i;
                    5'd13: begin cause_o[9:8] <= data_i[9:8]; cause_o[23:22] <= data_i[23:22]; end
                    5'd14: epc_o <= data_i;
                    default: ;
                endcase
            end
            case (excepttype_i)
                32'h00000001: take_exception(5'd0,  1'b1);
                32'h00000008: take_exception(5'd8,  1'b0);
                32'h0000000a: take_exception(5'd10, 1'b0);
                32'h0000000c: take_exception(5'd12, 1'b0);
                32'h0000000d: take_exception(5'd13, 1'b0);
                32'h0000000e: status_o[1] <= 1'b0;
                default: ;
            endcase
        end
    end

    always @* begin
        if (rst) data_o = 32'd0;
        else case (raddr_i)
            5'd9:  data_o = count_o;
            5'd11: data_o = compare_o;
            5'd12: data_o = status_o;
            5'd13: data_o = cause_o;
            5'd14: data_o = epc_o;
            5'd15: data_o = prid_o;
            5'd16: data_o = config_o;
            default: data_o = 32'hxxxxxxxx;
        endcase
    end
endmodule
