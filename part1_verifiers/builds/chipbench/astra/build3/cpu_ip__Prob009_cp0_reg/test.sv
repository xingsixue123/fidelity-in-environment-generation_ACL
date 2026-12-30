`timescale 1ns/1ps
module tb;
reg clk = '0;
reg rst = '0;
reg we_i = '0;
reg [4:0] waddr_i = '0;
reg [4:0] raddr_i = '0;
reg [31:0] data_i = '0;
reg [31:0] excepttype_i = '0;
reg [5:0] int_i = '0;
reg [31:0] current_inst_addr_i = '0;
reg is_in_delayslot_i = '0;
wire [31:0] data_o_ref, data_o_dut;
wire [31:0] count_o_ref, count_o_dut;
wire [31:0] compare_o_ref, compare_o_dut;
wire [31:0] status_o_ref, status_o_dut;
wire [31:0] cause_o_ref, cause_o_dut;
wire [31:0] epc_o_ref, epc_o_dut;
wire [31:0] config_o_ref, config_o_dut;
wire [31:0] prid_o_ref, prid_o_dut;
wire timer_int_o_ref, timer_int_o_dut;
integer errors=0, samples=0;
integer i,j,k,t;
reg checking=0;
reg [31:0] random_state=32'h7139ac4d;
function [31:0] rnd;
 begin
 random_state=random_state^(random_state<<13);
 random_state=random_state^(random_state>>17);
 random_state=random_state^(random_state<<5);
 rnd=random_state;
 end
endfunction
RefModule  ref_model (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_ref), .count_o(count_o_ref), .compare_o(compare_o_ref), .status_o(status_o_ref), .cause_o(cause_o_ref), .epc_o(epc_o_ref), .config_o(config_o_ref), .prid_o(prid_o_ref), .timer_int_o(timer_int_o_ref));
TopModule  dut (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_dut), .count_o(count_o_dut), .compare_o(compare_o_dut), .status_o(status_o_dut), .cause_o(cause_o_dut), .epc_o(epc_o_dut), .config_o(config_o_dut), .prid_o(prid_o_dut), .timer_int_o(timer_int_o_dut));
task check;
 reg bad;
 begin
 if(checking) begin
 bad=0;
 if({count_o_dut,compare_o_dut,status_o_dut,cause_o_dut,epc_o_dut,config_o_dut,prid_o_dut,timer_int_o_dut} !== {count_o_ref,compare_o_ref,status_o_ref,cause_o_ref,epc_o_ref,config_o_ref,prid_o_ref,timer_int_o_ref}) bad=1;
if(rst || raddr_i==9 || raddr_i==11 || raddr_i==12 || raddr_i==13 || raddr_i==14 || raddr_i==15 || raddr_i==16)
if(data_o_dut !== data_o_ref) bad=1;
 samples=samples+1;
 if(bad) begin
 errors=errors+1;
 if(errors<=8) $display("Mismatch at %0t", $time);
 end
 end
 end
endtask
task tick;
 begin
 #4; check; clk=1; #1; check;
 #4; clk=0; #1; check;
 end
endtask

task reset_dut;
 begin
 checking=0; rst=1; tick; tick; checking=1; check; rst=0;
 end
endtask


initial begin
 
 reset_dut;
 for(i=0;i<32;i=i+1) begin raddr_i=i;tick;end
// Count/compare equality uses pre-edge count; compare write clears sticky interrupt.
we_i=1;waddr_i=9;data_i=0;tick;waddr_i=11;data_i=8;tick;we_i=0;repeat(15) tick;
we_i=1;waddr_i=11;data_i=0;tick;we_i=0;repeat(5) tick;
we_i=1;waddr_i=9;data_i=32'hfffffffe;tick;we_i=0;repeat(4) tick;
for(i=0;i<32;i=i+1) begin we_i=1;waddr_i=i;data_i=rnd();raddr_i=i;tick;we_i=0;tick;end
for(i=0;i<2;i=i+1) for(j=0;j<2;j=j+1) for(k=0;k<16;k=k+1) begin
we_i=1;waddr_i=12;data_i=i?32'h10000002:32'h10000000;excepttype_i=0;tick;
we_i=0;excepttype_i=k;is_in_delayslot_i=j;current_inst_addr_i=32'h80001000+k*4;int_i=k;tick;
excepttype_i=0;for(t=9;t<=16;t=t+1) begin raddr_i=t;#1;check;end
end
repeat(600) begin
we_i=rnd()%3==0;waddr_i=9+rnd()%8;raddr_i=9+rnd()%8;data_i=rnd();
excepttype_i=rnd()%16;int_i=rnd();current_inst_addr_i=rnd();is_in_delayslot_i=rnd();tick;
end
excepttype_i=0;we_i=0;reset_dut;repeat(5) tick;
 #2; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
