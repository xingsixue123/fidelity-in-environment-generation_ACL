`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;integer i,j,k;reg checking=0;reg [31:0] random_state=32'h93ab712d;
function [31:0] rng;begin random_state=random_state^(random_state<<13);random_state=random_state^(random_state>>17);random_state=random_state^(random_state<<5);rng=random_state;end endfunction
reg clk=0;
reg rst=0;
reg we_i=0;
reg [4:0] waddr_i=0;
reg [4:0] raddr_i=0;
reg [31:0] data_i=0;
reg [31:0] excepttype_i=0;
reg [5:0] int_i=0;
reg [31:0] current_inst_addr_i=0;
reg is_in_delayslot_i=0;
wire [31:0] data_o_ref,data_o_dut;
wire [31:0] count_o_ref,count_o_dut;
wire [31:0] compare_o_ref,compare_o_dut;
wire [31:0] status_o_ref,status_o_dut;
wire [31:0] cause_o_ref,cause_o_dut;
wire [31:0] epc_o_ref,epc_o_dut;
wire [31:0] config_o_ref,config_o_dut;
wire [31:0] prid_o_ref,prid_o_dut;
wire timer_int_o_ref,timer_int_o_dut;
RefModule oracle(.clk(clk),.rst(rst),.we_i(we_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),.excepttype_i(excepttype_i),.int_i(int_i),.current_inst_addr_i(current_inst_addr_i),.is_in_delayslot_i(is_in_delayslot_i),.data_o(data_o_ref),.count_o(count_o_ref),.compare_o(compare_o_ref),.status_o(status_o_ref),.cause_o(cause_o_ref),.epc_o(epc_o_ref),.config_o(config_o_ref),.prid_o(prid_o_ref),.timer_int_o(timer_int_o_ref));
TopModule dut(.clk(clk),.rst(rst),.we_i(we_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),.excepttype_i(excepttype_i),.int_i(int_i),.current_inst_addr_i(current_inst_addr_i),.is_in_delayslot_i(is_in_delayslot_i),.data_o(data_o_dut),.count_o(count_o_dut),.compare_o(compare_o_dut),.status_o(status_o_dut),.cause_o(cause_o_dut),.epc_o(epc_o_dut),.config_o(config_o_dut),.prid_o(prid_o_dut),.timer_int_o(timer_int_o_dut));

task check;reg bad;begin if(checking)begin bad=0;samples=samples+1;
 if({count_o_dut,compare_o_dut,status_o_dut,cause_o_dut,epc_o_dut,config_o_dut,prid_o_dut,timer_int_o_dut} !== {count_o_ref,compare_o_ref,status_o_ref,cause_o_ref,epc_o_ref,config_o_ref,prid_o_ref,timer_int_o_ref})bad=1;
 if(rst || raddr_i==9 || (raddr_i>=11&&raddr_i<=16))if(data_o_dut!==data_o_ref)bad=1;
 if(bad)begin errors=errors+1;if(errors<=8)$display("Mismatch at %0t: expected %h, got %h",$time,{data_o_ref,count_o_ref,compare_o_ref,status_o_ref,cause_o_ref,epc_o_ref,config_o_ref,prid_o_ref,timer_int_o_ref},{data_o_dut,count_o_dut,compare_o_dut,status_o_dut,cause_o_dut,epc_o_dut,config_o_dut,prid_o_dut,timer_int_o_dut});end
 end end endtask
task tick;begin #2;check;#3;clk=1;#1;check;#4;clk=0;#1;check;end endtask
 task reset_all;begin #2;rst=1;#1;check;tick;tick;#2;rst=0;#1;check;end endtask
 task pulse_reset;begin #2;rst=1;#1;check;rst=0;#1;check;end endtask
always @(posedge clk)begin #0.1;checking=1;end
initial begin
rst=0;#1;reset_all;
we_i=0;for(i=0;i<32;i=i+1)begin raddr_i=i;tick;end
 we_i=1;waddr_i=9;data_i=0;tick;waddr_i=11;data_i=5;tick;we_i=0;repeat(12)tick;
 we_i=1;waddr_i=11;data_i=0;tick;waddr_i=9;data_i=32'hfffffffe;tick;we_i=0;repeat(6)tick;
 for(i=0;i<3200;i=i+1)begin we_i=(rng()%3!=0);waddr_i=(i%8==0)?rng():9+rng()%8;raddr_i=i%32;data_i=rng();int_i=rng();current_inst_addr_i=rng();is_in_delayslot_i=rng();
 case(i%10)0:excepttype_i=1;1:excepttype_i=8;2:excepttype_i=10;3:excepttype_i=12;4:excepttype_i=13;5:excepttype_i=14;6:excepttype_i=32'hdeadbeef;default:excepttype_i=0;endcase
 tick;if(i%239==0)pulse_reset;end
#2;check;$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #20000000; $display("TIMEOUT");$finish;end
endmodule
