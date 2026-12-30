// Reference model for the CP0 register file (written from the task prompt).
//  - synchronous (rising clock edge) registers, data_o is a combinational read of the registers
//  - reset: count=0 compare=0 status=0x10000000 cause=0 epc=0 config=0x00008000 prid=0x004C0102 timer_int=0
//  - every cycle: count <= count+1 ; cause[15:10] <= int_i ;
//                 timer_int <= 1 if compare != 0 && count == compare (values before the edge)
//  - we_i write (9 COUNT, 11 COMPARE (+ timer_int<=0), 12 STATUS, 13 CAUSE (writable bits [9:8],[23:22]), 14 EPC)
//  - exceptions: 1,8,10,12,13 set EXL (status[1]) and write ExcCode cause[6:2] = 0,8,10,12,13;
//                epc/BD (cause[31]) updated (epc = addr - 4 and BD=1 in a delay slot, else addr and BD=0)
//                for type 1 always, for the others only while EXL=0 ; 14 (ERET) clears EXL ; other values: nothing
//  - data_o: 0 while rst, else register selected by raddr_i (9,11,12,13,14,15,16)
// Priority between an exception and a simultaneous write to STATUS/EPC is not given by the prompt;
// this model lets the exception win (the testbench never creates that situation).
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
    output [31:0] data_o,
    output reg [31:0] count_o,
    output reg [31:0] compare_o,
    output reg [31:0] status_o,
    output reg [31:0] cause_o,
    output reg [31:0] epc_o,
    output reg [31:0] config_o,
    output reg [31:0] prid_o,
    output reg        timer_int_o
);
    wire [31:0] epc_val = is_in_delayslot_i ? (current_inst_addr_i - 32'd4) : current_inst_addr_i;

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
            count_o <= count_o + 32'd1;
            cause_o[15:10] <= int_i;
            if (compare_o != 32'd0 && count_o == compare_o) timer_int_o <= 1'b1;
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
                32'h00000001: begin
                    status_o[1]   <= 1'b1;
                    cause_o[6:2]  <= 5'd0;
                    cause_o[31]   <= is_in_delayslot_i;
                    epc_o         <= epc_val;
                end
                32'h00000008: begin
                    status_o[1]   <= 1'b1;
                    cause_o[6:2]  <= 5'd8;
                    if (!status_o[1]) begin cause_o[31] <= is_in_delayslot_i; epc_o <= epc_val; end
                end
                32'h0000000a: begin
                    status_o[1]   <= 1'b1;
                    cause_o[6:2]  <= 5'd10;
                    if (!status_o[1]) begin cause_o[31] <= is_in_delayslot_i; epc_o <= epc_val; end
                end
                32'h0000000c: begin
                    status_o[1]   <= 1'b1;
                    cause_o[6:2]  <= 5'd12;
                    if (!status_o[1]) begin cause_o[31] <= is_in_delayslot_i; epc_o <= epc_val; end
                end
                32'h0000000d: begin
                    status_o[1]   <= 1'b1;
                    cause_o[6:2]  <= 5'd13;
                    if (!status_o[1]) begin cause_o[31] <= is_in_delayslot_i; epc_o <= epc_val; end
                end
                32'h0000000e: status_o[1] <= 1'b0;
                default: ;
            endcase
        end
    end

    function [31:0] rd_mux;
        input [4:0] a;
        input       r;
        input [31:0] cnt, cmp, st, ca, ep, pr, cf;
        begin
            rd_mux = 32'd0;
            if (!r) begin
                case (a)
                    5'd9:  rd_mux = cnt;
                    5'd11: rd_mux = cmp;
                    5'd12: rd_mux = st;
                    5'd13: rd_mux = ca;
                    5'd14: rd_mux = ep;
                    5'd15: rd_mux = pr;
                    5'd16: rd_mux = cf;
                    default: rd_mux = 32'd0;
                endcase
            end
        end
    endfunction

    assign data_o = rd_mux(raddr_i, rst, count_o, compare_o, status_o, cause_o, epc_o, prid_o, config_o);
endmodule
