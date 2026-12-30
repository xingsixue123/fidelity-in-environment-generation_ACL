`timescale 1ns/1ps
module tb;
  reg clk=0;
  reg rst_n=0;
  reg [7:0] A=0;
  reg [7:0] B=0;
  reg vld_in=0;
  wire [15:0] lcm_out_ref;
  wire [15:0] lcm_out_dut;
  wire [7:0] mcd_out_ref;
  wire [7:0] mcd_out_dut;
  wire vld_out_ref;
  wire vld_out_dut;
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

  RefModule ref_inst(.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_ref), .mcd_out(mcd_out_ref), .vld_out(vld_out_ref));
  TopModule dut_inst(.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_out_dut), .mcd_out(mcd_out_dut), .vld_out(vld_out_dut));

  always #5 clk = ~clk;
  task check;
    begin
      samples=samples+1;
      if ((vld_out_ref === 1'b1 && !same(lcm_out_ref, lcm_out_dut, 16)) ||
          (vld_out_ref === 1'b1 && !same(mcd_out_ref, mcd_out_dut, 8)) ||
          !same(vld_out_ref, vld_out_dut, 1)) begin
        errors=errors+1;
        if(errors<=8) $display("Mismatch at %0t", $time);
      end
      
    end
  endtask
  always @(posedge clk or negedge clk) begin #1; check; end
  always @(negedge rst_n) begin #1; check; end

  task tick; begin @(negedge clk); #2; end endtask

  initial begin

    rst_n=1; #2; rst_n=0; #21; rst_n=1;

for(i=1;i<=20;i=i+1) begin
 tick; A=i; B=1+(i*7)%29; vld_in=1;
 tick; vld_in=0;
 repeat(65) tick;
end
tick; A=255; B=255; vld_in=1; tick; vld_in=0; repeat(5) tick;
tick; A=255; B=1; vld_in=1; tick; vld_in=0;
// All subsequent requests, including zero, occur during this long computation.
for(i=0;i<12;i=i+1) begin
 repeat(3) tick; A=(i==4)?0:rng(); B=rng(); vld_in=1;
 tick; vld_in=0;
end
repeat(80) tick;

    #12; $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
