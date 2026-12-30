`timescale 1ns/1ps
module tb;
  reg [7:0] A = 0;
  wire [15:0] B_ref, B_dut;
  integer errors=0, samples=0;
  reg checking=0, done=0;
  integer i,j,k,n;
  reg [31:0] seed=32'ha195a44b;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule oracle (.A(A), .B(B_ref));
  TopModule dut (.A(A), .B(B_dut));
  task check;
    reg bad;
    begin
      if(checking) begin
        samples=samples+1; bad=0;
        if ((1) && (B_dut !== B_ref)) begin
          bad=1;
          if(errors<8) $display("B at %0t: expected %h, got %h", $time, B_ref, B_dut);
        end
        if(bad) errors=errors+1;
      end
    end
  endtask
  task tick; begin #2; check(); end endtask

  initial begin
    checking=1;
    for(i=0;i<256;i=i+1) begin A=i; tick(); end
    done=1; $finish;
  end
  initial begin #10000000; $display("TIMEOUT"); $finish; end
  final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
