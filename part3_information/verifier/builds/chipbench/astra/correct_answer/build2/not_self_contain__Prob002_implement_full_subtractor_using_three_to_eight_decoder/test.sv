`timescale 1ns/1ps
module tb;
  reg A = 0;
  reg B = 0;
  reg Ci = 0;
  wire D_ref, D_dut;
  wire Co_ref, Co_dut;
  integer errors=0, samples=0;
  reg checking=0, done=0;
  integer i,j,k,n;
  reg [31:0] seed=32'h2e2ac13a;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule oracle (.A(A), .B(B), .Ci(Ci), .D(D_ref), .Co(Co_ref));
  TopModule dut (.A(A), .B(B), .Ci(Ci), .D(D_dut), .Co(Co_dut));
  task check;
    reg bad;
    begin
      if(checking) begin
        samples=samples+1; bad=0;
        if ((1) && (D_dut !== D_ref)) begin
          bad=1;
          if(errors<8) $display("D at %0t: expected %h, got %h", $time, D_ref, D_dut);
        end
        if ((1) && (Co_dut !== Co_ref)) begin
          bad=1;
          if(errors<8) $display("Co at %0t: expected %h, got %h", $time, Co_ref, Co_dut);
        end
        if(bad) errors=errors+1;
      end
    end
  endtask
  task tick; begin #2; check(); end endtask

  initial begin
    checking=1;
    for(i=0;i<8;i=i+1) begin {A,B,Ci}=i; tick(); end
    done=1; $finish;
  end
  initial begin #10000000; $display("TIMEOUT"); $finish; end
  final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
