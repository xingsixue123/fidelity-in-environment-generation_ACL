`timescale 1ns/1ps
module tb;
logic clk;
logic rst;
logic we_i;
logic [4:0] waddr_i;
logic [4:0] raddr_i;
logic [31:0] data_i;
logic [31:0] excepttype_i;
logic [5:0] int_i;
logic [31:0] current_inst_addr_i;
logic is_in_delayslot_i;
logic [31:0] data_o_ref;
logic [31:0] count_o_ref;
logic [31:0] compare_o_ref;
logic [31:0] status_o_ref;
logic [31:0] cause_o_ref;
logic [31:0] epc_o_ref;
logic [31:0] config_o_ref;
logic [31:0] prid_o_ref;
logic timer_int_o_ref;
logic [31:0] data_o_dut;
logic [31:0] count_o_dut;
logic [31:0] compare_o_dut;
logic [31:0] status_o_dut;
logic [31:0] cause_o_dut;
logic [31:0] epc_o_dut;
logic [31:0] config_o_dut;
logic [31:0] prid_o_dut;
logic timer_int_o_dut;
initial clk=0; always #5 clk=~clk;
RefModule good(.clk(clk),.rst(rst),.we_i(we_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),.excepttype_i(excepttype_i),.int_i(int_i),.current_inst_addr_i(current_inst_addr_i),.is_in_delayslot_i(is_in_delayslot_i),.data_o(data_o_ref),.count_o(count_o_ref),.compare_o(compare_o_ref),.status_o(status_o_ref),.cause_o(cause_o_ref),.epc_o(epc_o_ref),.config_o(config_o_ref),.prid_o(prid_o_ref),.timer_int_o(timer_int_o_ref));
TopModule dut(.clk(clk),.rst(rst),.we_i(we_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),.excepttype_i(excepttype_i),.int_i(int_i),.current_inst_addr_i(current_inst_addr_i),.is_in_delayslot_i(is_in_delayslot_i),.data_o(data_o_dut),.count_o(count_o_dut),.compare_o(compare_o_dut),.status_o(status_o_dut),.cause_o(cause_o_dut),.epc_o(epc_o_dut),.config_o(config_o_dut),.prid_o(prid_o_dut),.timer_int_o(timer_int_o_dut));
integer errors=0, samples=0;
task sample; reg bad; begin bad=0; for(int k=0;k<32;k=k+1) if(data_o_ref[k] !== 1'bx && data_o_ref[k] !== data_o_dut[k]) bad=1;
for(int k=0;k<32;k=k+1) if(count_o_ref[k] !== 1'bx && count_o_ref[k] !== count_o_dut[k]) bad=1;
for(int k=0;k<32;k=k+1) if(compare_o_ref[k] !== 1'bx && compare_o_ref[k] !== compare_o_dut[k]) bad=1;
for(int k=0;k<32;k=k+1) if(status_o_ref[k] !== 1'bx && status_o_ref[k] !== status_o_dut[k]) bad=1;
for(int k=0;k<32;k=k+1) if(cause_o_ref[k] !== 1'bx && cause_o_ref[k] !== cause_o_dut[k]) bad=1;
for(int k=0;k<32;k=k+1) if(epc_o_ref[k] !== 1'bx && epc_o_ref[k] !== epc_o_dut[k]) bad=1;
for(int k=0;k<32;k=k+1) if(config_o_ref[k] !== 1'bx && config_o_ref[k] !== config_o_dut[k]) bad=1;
for(int k=0;k<32;k=k+1) if(prid_o_ref[k] !== 1'bx && prid_o_ref[k] !== prid_o_dut[k]) bad=1;
if(timer_int_o_ref !== 1'bx && timer_int_o_ref !== timer_int_o_dut) bad=1;
 samples=samples+1; if(bad) errors=errors+1; end endtask
always @(posedge clk or negedge clk) begin #1; sample(); end
initial begin
rst=1;
we_i=0; waddr_i=0; raddr_i=0; data_i=0; excepttype_i=0; int_i=0; current_inst_addr_i=0; is_in_delayslot_i=0;
for(integer i=0;i<500;i=i+1) begin
  @(negedge clk);
  we_i=$urandom;
waddr_i=$urandom;
raddr_i=$urandom;
data_i=$urandom;
excepttype_i=$urandom;
int_i=$urandom;
current_inst_addr_i=$urandom;
is_in_delayslot_i=$urandom;
  rst=(i<2) ? 1 : 0;
  int_i=0; if(i%17==0) begin we_i=1; waddr_i=11; data_i=i+5; end
excepttype_i=0;int_i=0;raddr_i=(i%8)+9;if(i==2)raddr_i=0;if(waddr_i==13)we_i=0;if(i==8) begin we_i=1;waddr_i=9;data_i=10;end if(i==12) begin we_i=1;waddr_i=11;data_i=15;end if(i==30) begin we_i=1;waddr_i=12;data_i=32'h10000001;end if(i==40) begin we_i=1;waddr_i=14;data_i=32'h12345678;end case(i) 50:excepttype_i=1;60:excepttype_i=8;70:excepttype_i=14;80:excepttype_i=10;90:excepttype_i=12;100:excepttype_i=13;endcase if(excepttype_i)we_i=0;
end
#3 $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
