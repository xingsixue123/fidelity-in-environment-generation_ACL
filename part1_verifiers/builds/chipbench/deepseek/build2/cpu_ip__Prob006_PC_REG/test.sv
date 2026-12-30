`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg rst,flush,branch_flag_i; reg [5:0] stall; reg [31:0] new_pc,branch_target_address_i;
  wire [31:0] pc_r,pc_d; wire ce_r,ce_d;
  integer errors=0,samples=0,k;
  RefModule r(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),
    .branch_flag_i(branch_flag_i),.branch_target_address_i(branch_target_address_i),.pc(pc_r),.ce(ce_r));
  TopModule d(.clk(clk),.rst(rst),.stall(stall),.flush(flush),.new_pc(new_pc),
    .branch_flag_i(branch_flag_i),.branch_target_address_i(branch_target_address_i),.pc(pc_d),.ce(ce_d));
  task check; begin #1; samples=samples+1;
    if({pc_r,ce_r}!=={pc_d,ce_d}) begin errors=errors+1;
      if(errors<8) $display("Mismatch time=%0t rst=%b stall=%b flush=%b br=%b ref=%h/%b dut=%h/%b",$time,rst,stall,flush,branch_flag_i,pc_r,ce_r,pc_d,ce_d); end
  end endtask
  always @(posedge clk) check;
  initial begin
    rst=1; stall=0; flush=0; new_pc=0; branch_flag_i=0; branch_target_address_i=0;
    repeat(4) @(negedge clk);
    @(negedge clk); rst=0;
    repeat(10) @(negedge clk);
    @(negedge clk); stall=6'b000001; branch_flag_i=1; branch_target_address_i=32'h100;
    repeat(5) @(negedge clk);
    @(negedge clk); stall=0; branch_flag_i=0;
    repeat(5) @(negedge clk);
    @(negedge clk); branch_flag_i=1; branch_target_address_i=32'h12345678;
    @(negedge clk); branch_flag_i=0;
    repeat(5) @(negedge clk);
    @(negedge clk); stall=6'b000001; flush=1; new_pc=32'hDEADBEEF;
    @(negedge clk); stall=0; flush=0;
    repeat(5) @(negedge clk);
    for(k=0;k<5000;k=k+1) begin
      @(negedge clk);
      rst=($urandom%200)==0;
      stall=$urandom; flush=$urandom; branch_flag_i=$urandom;
      new_pc=$urandom; branch_target_address_i=$urandom;
    end
    @(negedge clk); rst=1; stall=0; flush=0; branch_flag_i=0;
    repeat(4) @(negedge clk);
    @(negedge clk); rst=0; repeat(10) @(negedge clk);
    $finish;
  end
  initial begin #2000000 $display("TIMEOUT"); $finish; end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
