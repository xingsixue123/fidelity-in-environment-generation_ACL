`timescale 1ns/1ps
module tb;
  reg [3:0] A_in = 0;
  reg [3:0] B_in = 0;
  reg C_1 = 0;
  wire [3:0] S_ref, S_dut;
  wire CO_ref, CO_dut;
  integer errors=0, samples=0;
  reg checking=0, done=0;
  integer i,j,k,n;
  reg [31:0] seed=32'h11a25cca;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule oracle (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_ref), .CO(CO_ref));
  TopModule dut (.A_in(A_in), .B_in(B_in), .C_1(C_1), .S(S_dut), .CO(CO_dut));
  task check;
    reg bad;
    begin
      if(checking) begin
        samples=samples+1; bad=0;
        if ((1) && (S_dut !== S_ref)) begin
          bad=1;
          if(errors<8) $display("S at %0t: expected %h, got %h", $time, S_ref, S_dut);
        end
        if ((1) && (CO_dut !== CO_ref)) begin
          bad=1;
          if(errors<8) $display("CO at %0t: expected %h, got %h", $time, CO_ref, CO_dut);
        end
        if(bad) errors=errors+1;
      end
    end
  endtask
  task tick; begin #2; check(); end endtask

  initial begin
    checking=1;
    for(i=0;i<512;i=i+1) begin {A_in,B_in,C_1}=i; tick(); end
    done=1; $finish;
  end
  initial begin #10000000; $display("TIMEOUT"); $finish; end
  final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
