`timescale 1ns/1ps
module tb;
reg clk=0; always #5 clk=~clk;
reg rst=1;
reg we_i=0;
reg [4:0] waddr_i=0;
reg [4:0] raddr_i=0;
reg [31:0] data_i=0;
reg [31:0] excepttype_i=0;
reg [5:0] int_i=0;
reg [31:0] current_inst_addr_i=0;
reg is_in_delayslot_i=0;
wire [31:0] data_o_r,data_o_c;
wire [31:0] count_o_r,count_o_c;
wire [31:0] compare_o_r,compare_o_c;
wire [31:0] status_o_r,status_o_c;
wire [31:0] cause_o_r,cause_o_c;
wire [31:0] epc_o_r,epc_o_c;
wire [31:0] config_o_r,config_o_c;
wire [31:0] prid_o_r,prid_o_c;
wire timer_int_o_r,timer_int_o_c;
integer errors=0,samples=0;
RefModule r(.clk(clk),.rst(rst),.we_i(we_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),.excepttype_i(excepttype_i),.int_i(int_i),.current_inst_addr_i(current_inst_addr_i),.is_in_delayslot_i(is_in_delayslot_i),.data_o(data_o_r),.count_o(count_o_r),.compare_o(compare_o_r),.status_o(status_o_r),.cause_o(cause_o_r),.epc_o(epc_o_r),.config_o(config_o_r),.prid_o(prid_o_r),.timer_int_o(timer_int_o_r));
TopModule dut(.clk(clk),.rst(rst),.we_i(we_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),.excepttype_i(excepttype_i),.int_i(int_i),.current_inst_addr_i(current_inst_addr_i),.is_in_delayslot_i(is_in_delayslot_i),.data_o(data_o_c),.count_o(count_o_c),.compare_o(compare_o_c),.status_o(status_o_c),.cause_o(cause_o_c),.epc_o(epc_o_c),.config_o(config_o_c),.prid_o(prid_o_c),.timer_int_o(timer_int_o_c));
task check;begin samples=samples+1;if((data_o_r !== data_o_c) || (count_o_r !== count_o_c) || (compare_o_r !== compare_o_c) || (status_o_r !== status_o_c) || (cause_o_r !== cause_o_c) || (epc_o_r !== epc_o_c) || (config_o_r !== config_o_c) || (prid_o_r !== prid_o_c) || (timer_int_o_r !== timer_int_o_c)) errors=errors+1;end endtask
always @(posedge clk) begin #1; if(testing) check();end
always @(negedge clk) begin #1; if(testing) check();end
reg testing=0;integer i;
initial begin
repeat(3) @(negedge clk);
rst=0;
testing=1;
for(i=0;i<600;i=i+1) begin
@(negedge clk);
we_i=$urandom;
waddr_i=$urandom;
raddr_i=$urandom;
data_i=$urandom;
excepttype_i=$urandom;
int_i=$urandom;
current_inst_addr_i=$urandom;
is_in_delayslot_i=$urandom;
waddr_i=(i%7)+9;raddr_i=(i/3)%8+9;we_i=(i%4)==0;excepttype_i=i%30==0?1:i%30==1?8:i%30==2?10:i%30==3?12:i%30==4?13:i%30==5?14:0;
if(i==300 || i==301) rst=1; else rst=0;
end
repeat(3) @(negedge clk);
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
