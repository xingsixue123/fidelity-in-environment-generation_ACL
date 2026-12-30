`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic rst,
    output logic we_i,
    output logic [4:0] waddr_i, raddr_i,
    output logic [31:0] data_i, excepttype_i, current_inst_addr_i,
    output logic [5:0] int_i,
    output logic is_in_delayslot_i
);
    integer k;
    initial begin
        rst = 1; we_i = 0; waddr_i = 0; raddr_i = 0; data_i = 0;
        excepttype_i = 0; current_inst_addr_i = 0; int_i = 0; is_in_delayslot_i = 0;
        repeat (3) @(posedge clk);
        rst <= 0;
        // Writes to all writable registers
        @(posedge clk); we_i <= 1; waddr_i <= 5'd9;  data_i <= 32'h00000100;
        @(posedge clk); we_i <= 1; waddr_i <= 5'd11; data_i <= 32'h00000120;
        @(posedge clk); we_i <= 1; waddr_i <= 5'd12; data_i <= 32'h00000002;
        @(posedge clk); we_i <= 1; waddr_i <= 5'd13; data_i <= 32'h00C00300;
        @(posedge clk); we_i <= 1; waddr_i <= 5'd14; data_i <= 32'h00000040;
        @(posedge clk); we_i <= 0;
        // Reads of every readable register
        for (k = 0; k < 20; k = k + 1) begin
            @(posedge clk); raddr_i <= (k % 10) + 8;
        end
        // Exceptions, with and without delay slot
        for (k = 0; k < 24; k = k + 1) begin
            @(posedge clk);
            raddr_i <= 5'd13;
            current_inst_addr_i <= 32'h1000 + k * 4;
            is_in_delayslot_i <= k[0];
            int_i <= k;
            case (k % 8)
                0: excepttype_i <= 32'h1;
                1: excepttype_i <= 32'h8;
                2: excepttype_i <= 32'ha;
                3: excepttype_i <= 32'hc;
                4: excepttype_i <= 32'hd;
                5: excepttype_i <= 32'he;
                default: excepttype_i <= 32'h0;
            endcase
        end
        // Random traffic
        repeat (500) @(posedge clk) begin
            we_i <= ($urandom % 6) == 0;
            waddr_i <= $urandom;
            raddr_i <= $urandom;
            data_i <= $urandom;
            excepttype_i <= (($urandom % 20) == 0) ? {28'd0, $urandom_range(0, 15)} : 32'd0;
            current_inst_addr_i <= $urandom;
            int_i <= $urandom;
            is_in_delayslot_i <= $urandom;
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic rst, we_i;
    logic [4:0] waddr_i, raddr_i;
    logic [31:0] data_i, excepttype_i, current_inst_addr_i;
    logic [5:0] int_i;
    logic is_in_delayslot_i;
    logic [31:0] do_r, do_d, cnt_r, cnt_d, cmp_r, cmp_d, st_r, st_d;
    logic [31:0] ca_r, ca_d, epc_r, epc_d, cfg_r, cfg_d, prid_r, prid_d;
    logic ti_r, ti_d;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i),
                      .data_i(data_i), .excepttype_i(excepttype_i), .current_inst_addr_i(current_inst_addr_i),
                      .int_i(int_i), .is_in_delayslot_i(is_in_delayslot_i));
    RefModule r(.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i),
                .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i),
                .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i),
                .data_o(do_r), .count_o(cnt_r), .compare_o(cmp_r), .status_o(st_r),
                .cause_o(ca_r), .epc_o(epc_r), .config_o(cfg_r), .prid_o(prid_r), .timer_int_o(ti_r));
    TopModule d(.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i),
                .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i),
                .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i),
                .data_o(do_d), .count_o(cnt_d), .compare_o(cmp_d), .status_o(st_d),
                .cause_o(ca_d), .epc_o(epc_d), .config_o(cfg_d), .prid_o(prid_d), .timer_int_o(ti_d));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if ({do_r,cnt_r,cmp_r,st_r,ca_r,epc_r,cfg_r,prid_r,ti_r} !==
            {do_d,cnt_d,cmp_d,st_d,ca_d,epc_d,cfg_d,prid_d,ti_d}) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #3000000; $display("TIMEOUT"); $finish; end
endmodule
