`timescale 1ns/1ps
`default_nettype wire
// MIPS-style CP0 register file (COUNT 9, COMPARE 11, STATUS 12, CAUSE 13, EPC 14, PRID 15, CONFIG 16).
// All registers update on posedge clk; synchronous active-high reset.  data_o is a combinational read port.
// Per cycle (not in reset), later statements override earlier ones for the same bit:
//   1. count_o <= count_o + 1, cause_o[15:10] <= int_i, timer_int_o <= 1 if compare_o != 0 && count_o == compare_o (old values)
//   2. register write (we_i / waddr_i): COUNT (replaces the increment), COMPARE (also clears timer_int_o), STATUS, EPC,
//      CAUSE (only IP[1:0]=cause[9:8], IV=cause[23], WP=cause[22] are writable)
//   3. exception (excepttype_i):  0x1 interrupt: EXL<=1, ExcCode=0, BD<=in_delayslot, EPC<=addr(-4 if delay slot)  (regardless of EXL)
//                                 0x8/0xa/0xd/0xc: EXL<=1, ExcCode=8/10/13/12; BD and EPC loaded only while EXL (old) is 0
//                                 0xe ERET: EXL<=0
module RefModule (
    input         clk,
    input         rst,
    input         we_i,
    input  [4:0]  waddr_i,
    input  [4:0]  raddr_i,
    input  [31:0] data_i,
    input  [31:0] excepttype_i,
    input  [5:0]  int_i,
    input  [31:0] current_inst_addr_i,
    input         is_in_delayslot_i,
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
    localparam [4:0] R_COUNT = 5'd9, R_COMPARE = 5'd11, R_STATUS = 5'd12, R_CAUSE = 5'd13,
                     R_EPC = 5'd14, R_PRID = 5'd15, R_CONFIG = 5'd16;

    wire [31:0] epc_new = is_in_delayslot_i ? (current_inst_addr_i - 32'd4) : current_inst_addr_i;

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
                    R_COUNT:   count_o <= data_i;
                    R_COMPARE: begin
                        compare_o   <= data_i;
                        timer_int_o <= 1'b0;
                    end
                    R_STATUS:  status_o <= data_i;
                    R_EPC:     epc_o <= data_i;
                    R_CAUSE: begin
                        cause_o[9:8] <= data_i[9:8];
                        cause_o[23]  <= data_i[23];
                        cause_o[22]  <= data_i[22];
                    end
                    default: ;
                endcase
            end

            case (excepttype_i)
                32'h0000_0001: begin
                    epc_o        <= epc_new;
                    cause_o[31]  <= is_in_delayslot_i;
                    status_o[1]  <= 1'b1;
                    cause_o[6:2] <= 5'd0;
                end
                32'h0000_0008, 32'h0000_000a, 32'h0000_000d, 32'h0000_000c: begin
                    if (status_o[1] == 1'b0) begin
                        epc_o       <= epc_new;
                        cause_o[31] <= is_in_delayslot_i;
                    end
                    status_o[1]  <= 1'b1;
                    cause_o[6:2] <= (excepttype_i == 32'h8) ? 5'd8 : (excepttype_i == 32'ha) ? 5'd10 :
                                    (excepttype_i == 32'hc) ? 5'd12 : 5'd13;
                end
                32'h0000_000e: status_o[1] <= 1'b0;
                default: ;
            endcase
        end
    end

    always @* begin
        if (rst) data_o = 32'd0;
        else begin
            case (raddr_i)
                R_COUNT:   data_o = count_o;
                R_COMPARE: data_o = compare_o;
                R_STATUS:  data_o = status_o;
                R_CAUSE:   data_o = cause_o;
                R_EPC:     data_o = epc_o;
                R_PRID:    data_o = prid_o;
                R_CONFIG:  data_o = config_o;
                default:   data_o = 32'd0;   // not defined by the prompt (not compared by the tb)
            endcase
        end
    end
endmodule
