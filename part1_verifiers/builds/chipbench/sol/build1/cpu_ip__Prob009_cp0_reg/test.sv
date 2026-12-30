`timescale 1ns/1ps
module tb;
reg clk=0; initial forever #5 clk=~clk;
reg  rst;
reg  we_i;
reg  is_in_delayslot_i;
reg [4:0] waddr_i;
reg [4:0] raddr_i;
reg [31:0] data_i;
reg [31:0] excepttype_i;
reg [31:0] current_inst_addr_i;
reg [5:0] int_i;
wire [31:0] data_o_ref, data_o_dut;
wire [31:0] count_o_ref, count_o_dut;
wire [31:0] compare_o_ref, compare_o_dut;
wire [31:0] status_o_ref, status_o_dut;
wire [31:0] cause_o_ref, cause_o_dut;
wire [31:0] epc_o_ref, epc_o_dut;
wire [31:0] config_o_ref, config_o_dut;
wire [31:0] prid_o_ref, prid_o_dut;
wire  timer_int_o_ref, timer_int_o_dut;
RefModule ref_inst(.clk(clk),.rst(rst),.we_i(we_i),.is_in_delayslot_i(is_in_delayslot_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),.excepttype_i(excepttype_i),.current_inst_addr_i(current_inst_addr_i),.int_i(int_i),.data_o(data_o_ref),.count_o(count_o_ref),.compare_o(compare_o_ref),.status_o(status_o_ref),.cause_o(cause_o_ref),.epc_o(epc_o_ref),.config_o(config_o_ref),.prid_o(prid_o_ref),.timer_int_o(timer_int_o_ref));
TopModule dut_inst(.clk(clk),.rst(rst),.we_i(we_i),.is_in_delayslot_i(is_in_delayslot_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),.excepttype_i(excepttype_i),.current_inst_addr_i(current_inst_addr_i),.int_i(int_i),.data_o(data_o_dut),.count_o(count_o_dut),.compare_o(compare_o_dut),.status_o(status_o_dut),.cause_o(cause_o_dut),.epc_o(epc_o_dut),.config_o(config_o_dut),.prid_o(prid_o_dut),.timer_int_o(timer_int_o_dut));
integer errors=0,samples=0;
always @(posedge clk or negedge clk) begin
 #1; if($time>20 && (1'b1)) begin samples=samples+1; if({data_o_ref,count_o_ref,compare_o_ref,status_o_ref,cause_o_ref,epc_o_ref,config_o_ref,prid_o_ref,timer_int_o_ref} !== {data_o_dut,count_o_dut,compare_o_dut,status_o_dut,cause_o_dut,epc_o_dut,config_o_dut,prid_o_dut,timer_int_o_dut}) begin errors=errors+1; if(errors<12) $display("Mismatch at %0t ref=%h dut=%h",$time,{data_o_ref,count_o_ref,compare_o_ref,status_o_ref,cause_o_ref,epc_o_ref,config_o_ref,prid_o_ref,timer_int_o_ref},{data_o_dut,count_o_dut,compare_o_dut,status_o_dut,cause_o_dut,epc_o_dut,config_o_dut,prid_o_dut,timer_int_o_dut}); end end
end
integer step;
initial begin
 rst=1;
 we_i=0;
 is_in_delayslot_i=0;
 waddr_i=0;
 raddr_i=0;
 data_i=0;
 excepttype_i=0;
 current_inst_addr_i=0;
 int_i=0;
 #17;
 rst=0;
 for(step=0;step<2400;step=step+1) begin
 @(negedge clk);
 rst=($urandom_range(0,149)==0)?1:0;
 we_i=$urandom;
 is_in_delayslot_i=$urandom;
 waddr_i=$urandom;
 raddr_i=$urandom;
 data_i=$urandom;
 case(step%20) 0:excepttype_i=0;1:excepttype_i=1;2:excepttype_i=8;3:excepttype_i=10;4:excepttype_i=12;5:excepttype_i=13;6:excepttype_i=14;default:excepttype_i=0;endcase
 current_inst_addr_i=$urandom;
 int_i=$urandom;
 if(step%50==0) begin we_i=1;waddr_i=11;data_i=count_o_ref+5;end
 end
 #3;$finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
