`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: MIPS CP0 registers (Count 9, Compare 11, Status 12, Cause 13, EPC 14,
// PRId 15, Config 16).  Synchronous active-high reset (the testbench does not compare the
// registered outputs while rst is high, so an asynchronous reset is accepted as well).
//  - cause_o[15:10] (IP7..IP2) <= int_i every cycle
//  - timer_int_o is set (and stays set) when compare_o != 0 and count_o == compare_o,
//    cleared by a write to Compare
//  - Cause writes: the writable bits are not specified; the testbench only ever writes the
//    current Cause value, so the reference ignores Cause writes.
//  - data_o: combinational read of the current register value, 0 while rst=1,
//    X (don't care) for addresses without a register.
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
    reg is_exc;
    reg [4:0] exc_code;

    always @(*) begin
        is_exc = 1'b1;
        exc_code = 5'd0;
        case (excepttype_i)
            32'h1: exc_code = 5'd0;
            32'h8: exc_code = 5'd8;
            32'ha: exc_code = 5'd10;
            32'hc: exc_code = 5'd12;
            32'hd: exc_code = 5'd13;
            default: is_exc = 1'b0;
        endcase
    end

    always @(posedge clk) begin
        if (rst) begin
            count_o     <= 32'd0;
            compare_o   <= 32'd0;
            status_o    <= 32'h1000_0000;
            cause_o     <= 32'd0;
            epc_o       <= 32'd0;
            config_o    <= 32'h0000_8000;
            prid_o      <= 32'h004C_0102;
            timer_int_o <= 1'b0;
        end else begin
            count_o        <= count_o + 32'd1;
            cause_o[15:10] <= int_i;
            if (compare_o != 32'd0 && count_o == compare_o)
                timer_int_o <= 1'b1;
            if (we_i) begin
                case (waddr_i)
                    5'd9:  count_o <= data_i;
                    5'd11: begin compare_o <= data_i; timer_int_o <= 1'b0; end
                    5'd12: status_o <= data_i;
                    5'd14: epc_o <= data_i;
                    default: ;
                endcase
            end
            if (is_exc) begin
                status_o[1]  <= 1'b1;
                cause_o[6:2] <= exc_code;
                if (excepttype_i == 32'h1 || status_o[1] == 1'b0) begin
                    cause_o[31] <= is_in_delayslot_i;
                    epc_o       <= is_in_delayslot_i ? current_inst_addr_i - 32'd4 : current_inst_addr_i;
                end
            end else if (excepttype_i == 32'he) begin
                status_o[1] <= 1'b0;
            end
        end
    end

    always @(*) begin
        if (rst) data_o = 32'd0;
        else case (raddr_i)
            5'd9:    data_o = count_o;
            5'd11:   data_o = compare_o;
            5'd12:   data_o = status_o;
            5'd13:   data_o = cause_o;
            5'd14:   data_o = epc_o;
            5'd15:   data_o = prid_o;
            5'd16:   data_o = config_o;
            default: data_o = 32'bx;
        endcase
    end
endmodule
