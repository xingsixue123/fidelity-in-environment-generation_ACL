`timescale 1ns/1ps
module tb;
reg rst,we_i,is_in_delayslot_i; reg [4:0] waddr_i,raddr_i; reg [31:0] data_i,excepttype_i,current_inst_addr_i; reg [5:0] int_i;
wire [31:0] data_o_ref,data_o_dut;
wire [31:0] count_o_ref,count_o_dut;
wire [31:0] compare_o_ref,compare_o_dut;
wire [31:0] status_o_ref,status_o_dut;
wire [31:0] cause_o_ref,cause_o_dut;
wire [31:0] epc_o_ref,epc_o_dut;
wire [31:0] config_o_ref,config_o_dut;
wire [31:0] prid_o_ref,prid_o_dut;
wire timer_int_o_ref,timer_int_o_dut;
reg clk=0; always #5 clk=~clk;
integer errors=0,samples=0,i;
RefModule ref_i(.rst(rst),.we_i(we_i),.is_in_delayslot_i(is_in_delayslot_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),.excepttype_i(excepttype_i),.current_inst_addr_i(current_inst_addr_i),.int_i(int_i),.clk(clk),.data_o(data_o_ref),.count_o(count_o_ref),.compare_o(compare_o_ref),.status_o(status_o_ref),.cause_o(cause_o_ref),.epc_o(epc_o_ref),.config_o(config_o_ref),.prid_o(prid_o_ref),.timer_int_o(timer_int_o_ref));
TopModule dut(.rst(rst),.we_i(we_i),.is_in_delayslot_i(is_in_delayslot_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),.excepttype_i(excepttype_i),.current_inst_addr_i(current_inst_addr_i),.int_i(int_i),.clk(clk),.data_o(data_o_dut),.count_o(count_o_dut),.compare_o(compare_o_dut),.status_o(status_o_dut),.cause_o(cause_o_dut),.epc_o(epc_o_dut),.config_o(config_o_dut),.prid_o(prid_o_dut),.timer_int_o(timer_int_o_dut));
task sample;begin #1;samples=samples+1;if({data_o_ref,count_o_ref,compare_o_ref,status_o_ref,cause_o_ref,epc_o_ref,config_o_ref,prid_o_ref,timer_int_o_ref} !== {data_o_dut,count_o_dut,compare_o_dut,status_o_dut,cause_o_dut,epc_o_dut,config_o_dut,prid_o_dut,timer_int_o_dut}) errors=errors+1;end endtask
task tick;begin @(posedge clk);sample;end endtask
initial begin
  rst=0;
  #2 sample;
  repeat(2) tick;
  @(negedge clk); rst=1;
  for(i=0;i<1000;i=i+1) begin rst=0; we_i=$urandom; waddr_i=$urandom; raddr_i=$urandom; data_i=$urandom; int_i=$urandom; current_inst_addr_i=$urandom; is_in_delayslot_i=$urandom; excepttype_i=(i%23==0)?32'h1:(i%23==1)?32'h8:(i%23==2)?32'ha:(i%23==3)?32'hc:(i%23==4)?32'hd:(i%23==5)?32'he:0; tick; @(negedge clk); end
  rst=0; #1 sample;
  $finish;
end
initial begin #200000 $display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
