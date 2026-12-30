`timescale 1ps/1ps
module tb;
  reg clk=0,rst_n; reg [7:0] a,b,c; logic [7:0] d_ref,d_dut;
  integer errors=0,samples=0,i;
  always #5 clk=~clk;
  RefModule u_ref(.clk,.rst_n,.a,.b,.c,.d(d_ref));
  TopModule dut(.clk,.rst_n,.a,.b,.c,.d(d_dut));
  always @(posedge clk) begin #1; samples++; if(d_dut!==d_ref) errors++; end
  initial begin
    rst_n=0; a=0;b=0;c=0; @(negedge clk); rst_n=1;
    for(i=0;i<800;i++) begin
      @(negedge clk); a=$urandom&255; b=$urandom&255; c=$urandom&255;
      if(i==100) begin @(negedge clk); rst_n=0; #1; samples++; if(d_dut!==d_ref) errors++; @(negedge clk); rst_n=1; end
    end
    #2 $finish;
  end
  initial begin #100000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
