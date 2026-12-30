`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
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
wire [31:0] data_o_r,data_o_d;
wire [31:0] count_o_r,count_o_d;
wire [31:0] compare_o_r,compare_o_d;
wire [31:0] status_o_r,status_o_d;
wire [31:0] cause_o_r,cause_o_d;
wire [31:0] epc_o_r,epc_o_d;
wire [31:0] config_o_r,config_o_d;
wire [31:0] prid_o_r,prid_o_d;
wire timer_int_o_r,timer_int_o_d;
RefModule ref_inst(.clk(clk),.rst(rst),.we_i(we_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),.excepttype_i(excepttype_i),.int_i(int_i),.current_inst_addr_i(current_inst_addr_i),.is_in_delayslot_i(is_in_delayslot_i),.data_o(data_o_r),.count_o(count_o_r),.compare_o(compare_o_r),.status_o(status_o_r),.cause_o(cause_o_r),.epc_o(epc_o_r),.config_o(config_o_r),.prid_o(prid_o_r),.timer_int_o(timer_int_o_r));
TopModule dut_inst(.clk(clk),.rst(rst),.we_i(we_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),.excepttype_i(excepttype_i),.int_i(int_i),.current_inst_addr_i(current_inst_addr_i),.is_in_delayslot_i(is_in_delayslot_i),.data_o(data_o_d),.count_o(count_o_d),.compare_o(compare_o_d),.status_o(status_o_d),.cause_o(cause_o_d),.epc_o(epc_o_d),.config_o(config_o_d),.prid_o(prid_o_d),.timer_int_o(timer_int_o_d));
always #5 clk=~clk;
task check; begin samples=samples+1; if((data_o_r !== data_o_d) || (count_o_r !== count_o_d) || (compare_o_r !== compare_o_d) || (status_o_r !== status_o_d) || (cause_o_r !== cause_o_d) || (epc_o_r !== epc_o_d) || (config_o_r !== config_o_d) || (prid_o_r !== prid_o_d) || (timer_int_o_r !== timer_int_o_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "cpu_ip__Prob009_cp0_reg",$time);end end endtask
initial rst=1;
integer k; initial begin
#2; check; #18;
rst=0;
we_i=0;
waddr_i=0;
raddr_i=0;
data_i=0;
excepttype_i=0;
int_i=0;
current_inst_addr_i=0;
is_in_delayslot_i=0;
for(k=0;k<600;k=k+1) begin @(negedge clk); #1;
we_i=(k%4!=3);
waddr_i=(k%5==0?9:k%5==1?11:k%5==2?12:k%5==3?13:14);
raddr_i=(k%8==0?9:k%8==1?11:k%8==2?12:k%8==3?13:k%8==4?14:k%8==5?15:k%8==6?16:0);
data_i=(waddr_i==11?count_o_r+2:$random);
excepttype_i=(k%20==0?1:k%20==1?8:k%20==2?10:k%20==3?12:k%20==4?13:k%20==5?14:0);
int_i=$random;
current_inst_addr_i=$random;
is_in_delayslot_i=$random;
if(k%137==136) rst=1; else rst=0;
#2; check; @(posedge clk); #2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
