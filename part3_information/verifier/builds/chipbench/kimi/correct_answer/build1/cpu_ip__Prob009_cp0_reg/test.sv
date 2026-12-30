`timescale 1ns/1ps
module tb;
    integer errors = 0;
    integer samples = 0;
    integer i;
    integer j;
    reg clk = 0;
    always #5 clk = ~clk;
    reg rst;
    reg we_i;
    reg [4:0] waddr_i;
    reg [4:0] raddr_i;
    reg [31:0] data_i;
    reg [31:0] excepttype_i;
    reg [5:0] int_i;
    reg [31:0] current_inst_addr_i;
    reg is_in_delayslot_i;
    wire [31:0] data_o;
    wire [31:0] count_o;
    wire [31:0] compare_o;
    wire [31:0] status_o;
    wire [31:0] cause_o;
    wire [31:0] epc_o;
    wire [31:0] config_o;
    wire [31:0] prid_o;
    wire timer_int_o;
    wire [31:0] data_o_ref;
    wire [31:0] data_o_dut;
    wire [31:0] count_o_ref;
    wire [31:0] count_o_dut;
    wire [31:0] compare_o_ref;
    wire [31:0] compare_o_dut;
    wire [31:0] status_o_ref;
    wire [31:0] status_o_dut;
    wire [31:0] cause_o_ref;
    wire [31:0] cause_o_dut;
    wire [31:0] epc_o_ref;
    wire [31:0] epc_o_dut;
    wire [31:0] config_o_ref;
    wire [31:0] config_o_dut;
    wire [31:0] prid_o_ref;
    wire [31:0] prid_o_dut;
    wire timer_int_o_ref;
    wire timer_int_o_dut;

    RefModule ref_i (
        .clk(clk),
        .rst(rst),
        .we_i(we_i),
        .waddr_i(waddr_i),
        .raddr_i(raddr_i),
        .data_i(data_i),
        .excepttype_i(excepttype_i),
        .int_i(int_i),
        .current_inst_addr_i(current_inst_addr_i),
        .is_in_delayslot_i(is_in_delayslot_i),
        .data_o(data_o_ref),
        .count_o(count_o_ref),
        .compare_o(compare_o_ref),
        .status_o(status_o_ref),
        .cause_o(cause_o_ref),
        .epc_o(epc_o_ref),
        .config_o(config_o_ref),
        .prid_o(prid_o_ref),
        .timer_int_o(timer_int_o_ref));
    TopModule dut_i (
        .clk(clk),
        .rst(rst),
        .we_i(we_i),
        .waddr_i(waddr_i),
        .raddr_i(raddr_i),
        .data_i(data_i),
        .excepttype_i(excepttype_i),
        .int_i(int_i),
        .current_inst_addr_i(current_inst_addr_i),
        .is_in_delayslot_i(is_in_delayslot_i),
        .data_o(data_o_dut),
        .count_o(count_o_dut),
        .compare_o(compare_o_dut),
        .status_o(status_o_dut),
        .cause_o(cause_o_dut),
        .epc_o(epc_o_dut),
        .config_o(config_o_dut),
        .prid_o(prid_o_dut),
        .timer_int_o(timer_int_o_dut));

    task check; begin
        #1; samples = samples + 1;
        if ({data_o_ref, count_o_ref, compare_o_ref, status_o_ref, cause_o_ref, epc_o_ref, config_o_ref, prid_o_ref, timer_int_o_ref} !== {data_o_dut, count_o_dut, compare_o_dut, status_o_dut, cause_o_dut, epc_o_dut, config_o_dut, prid_o_dut, timer_int_o_dut}) errors = errors + 1;
    end endtask

    task tick; begin
        @(posedge clk); check;
    end endtask

    initial begin
rst=1;we_i=0;waddr_i=0;raddr_i=0;data_i=0;excepttype_i=0;int_i=0;current_inst_addr_i=0;is_in_delayslot_i=0;check;tick;rst=0;
for(i=0;i<32;i=i+1)begin raddr_i=i;check;end
we_i=1;waddr_i=11;data_i=5;tick;we_i=0;repeat(8)tick;
for(i=0;i<16;i=i+1)begin @(negedge clk);excepttype_i=i;is_in_delayslot_i=i[0];current_inst_addr_i=32'h1000+i*4;raddr_i=14;tick;end
excepttype_i=0;
repeat(700)begin @(negedge clk);rst=($urandom%100==0);we_i=$urandom;waddr_i=$urandom;raddr_i=$urandom;data_i=$urandom;excepttype_i=($urandom%4==0)?$urandom_range(0,15):0;int_i=$urandom;current_inst_addr_i=$urandom;is_in_delayslot_i=$urandom;tick;end
        $finish;
    end

    initial begin #200000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
