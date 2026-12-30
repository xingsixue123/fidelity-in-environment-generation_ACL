`timescale 1ns/1ps
module tb;
  reg clk=0;
  reg rst=0;
  reg [5:0] stall=0;
  reg flush=0;
  reg [31:0] new_pc=0;
  reg branch_flag_i=0;
  reg [31:0] branch_target_address_i=0;
  wire [31:0] pc_ref;
  wire [31:0] pc_dut;
  wire ce_ref;
  wire ce_dut;
  integer errors=0, samples=0;
  integer i,j,k;
  reg [31:0] seed=32'h58ab1e37;
  function automatic [31:0] rng;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  // Only X bits in the reference are wildcards; Z must match exactly.
  function automatic same(input [255:0] a,b, input integer n);
    integer bitno;
    begin same=1; for(bitno=0;bitno<n;bitno=bitno+1)
      if(a[bitno] !== 1'bx && a[bitno] !== b[bitno]) same=0;
    end
  endfunction

  RefModule ref_inst(.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_ref), .ce(ce_ref));
  TopModule dut_inst(.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_dut), .ce(ce_dut));

  always #5 clk = ~clk;
  task check;
    begin
      samples=samples+1;
      if (!same(pc_ref, pc_dut, 32) ||
          !same(ce_ref, ce_dut, 1)) begin
        errors=errors+1;
        if(errors<=8) $display("Mismatch at %0t", $time);
      end
      
    end
  endtask
  always @(posedge clk or negedge clk) begin #1; check; end

  task tick; begin @(negedge clk); #2; end endtask

  initial begin

    rst=0; #2; rst=1; #21; rst=0;

repeat(10) tick;
for(i=0;i<64;i=i+1) begin tick; stall=i; branch_flag_i=1; branch_target_address_i=32'hfffffffc-i*4; end
repeat(2000) begin tick; stall=rng(); flush=(rng()%5)==0; new_pc=rng(); branch_flag_i=rng(); branch_target_address_i=rng(); end
tick; stall=0; flush=1; new_pc=32'hfffffffc; tick; flush=0; branch_flag_i=0; repeat(5) tick;

    #12; $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
