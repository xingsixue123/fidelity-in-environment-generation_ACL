`timescale 1ns/1ps
module tb;
reg rst; reg [5:0] stall; reg flush; reg [31:0] new_pc,branch_target_address_i; reg branch_flag_i;
wire [31:0] pc_ref,pc_dut;
wire ce_ref,ce_dut;
reg clk=0; always #5 clk=~clk;
integer errors=0,samples=0,i;
RefModule ref_i(.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),.branch_target_address_i(branch_target_address_i),.branch_flag_i(branch_flag_i),.clk(clk),.pc(pc_ref),.ce(ce_ref));
TopModule dut(.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),.branch_target_address_i(branch_target_address_i),.branch_flag_i(branch_flag_i),.clk(clk),.pc(pc_dut),.ce(ce_dut));
task sample;begin #1;samples=samples+1;if({pc_ref,ce_ref} !== {pc_dut,ce_dut}) errors=errors+1;end endtask
task tick;begin @(posedge clk);sample;end endtask
initial begin
  rst=0;
  #2 sample;
  repeat(2) tick;
  @(negedge clk); rst=1;
  for(i=0;i<1000;i=i+1) begin rst=0; stall=$urandom; flush=($urandom%8==0); new_pc=$urandom; branch_flag_i=$urandom; branch_target_address_i=$urandom; tick; @(negedge clk); end
  rst=0; #1 sample;
  $finish;
end
initial begin #200000 $display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
